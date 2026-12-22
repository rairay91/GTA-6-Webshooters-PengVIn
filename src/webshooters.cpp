#include "pengvin_mod.h"
#include <algorithm>
#include <atomic>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <mutex>
#include <string>
#include <vector>

namespace {
const pengvin_host_api_t* g_host = nullptr;
uint64_t g_ready_subscription = 0;
std::mutex g_mutex;
std::vector<uint64_t> g_vfs_handles;
std::atomic<bool> g_stopped{false};

std::string view(pengvin_utf8_t v) {
    if (!v.data || !v.len) return {};
    return std::string(reinterpret_cast<const char*>(v.data), v.len);
}
pengvin_utf8_t utf8(const std::string& s) {
    return {reinterpret_cast<const uint8_t*>(s.data()), s.size()};
}
void log_msg(pengvin_log_level_t level, const std::string& s) {
    if (g_host && g_host->log) g_host->log(g_host->ctx, level, utf8(s));
}
std::string json_escape(const std::string& s) {
    std::string out;
    for (unsigned char c : s) {
        switch (c) {
            case '"': out += "\\\""; break;
            case '\\': out += "\\\\"; break;
            case '\n': out += "\\n"; break;
            case '\r': out += "\\r"; break;
            case '\t': out += "\\t"; break;
            default: if (c < 0x20) out += ' '; else out += static_cast<char>(c);
        }
    }
    return out;
}
void register_scripts() {
    if (!g_host || !g_host->events.emit || g_stopped.load()) return;
    const std::string mod_dir = view(g_host->mod_dir);
    if (mod_dir.empty()) {
        log_msg(PENGVIN_LOG_WARN, "webshooters: PengVIn did not provide mod_dir; cannot register Luau scripts");
        return;
    }
    const auto scripts = (std::filesystem::path(mod_dir) / "scripts").string();
    if (!std::filesystem::is_directory(scripts)) {
        log_msg(PENGVIN_LOG_WARN, "webshooters: scripts directory is missing: " + scripts);
        return;
    }
    const std::string payload = "{\"name\":\"webshooters\",\"dir\":\"" + json_escape(scripts) + "\"}";
    if (!g_host->events.emit(g_host->events.ctx, PENGVIN_UTF8_LIT("vise:register_scripts"), utf8(payload), PENGVIN_EVENT_EXCLUDE_SELF)) {
        log_msg(PENGVIN_LOG_WARN, "webshooters: VISE script registration event was not accepted");
    } else {
        log_msg(PENGVIN_LOG_INFO, "webshooters: registered VISE Luau scripts from " + scripts);
    }
}
void on_vise_ready(uintptr_t, pengvin_utf8_t, pengvin_utf8_t) { register_scripts(); }

uint16_t u16(const std::vector<uint8_t>& b, size_t& p) {
    if (p + 2 > b.size()) throw 1;
    uint16_t v = uint16_t(b[p]) | (uint16_t(b[p+1]) << 8); p += 2; return v;
}
uint32_t u32(const std::vector<uint8_t>& b, size_t& p) {
    if (p + 4 > b.size()) throw 1;
    uint32_t v = uint32_t(b[p]) | (uint32_t(b[p+1]) << 8) | (uint32_t(b[p+2]) << 16) | (uint32_t(b[p+3]) << 24); p += 4; return v;
}
uint64_t u64(const std::vector<uint8_t>& b, size_t& p) {
    if (p + 8 > b.size()) throw 1;
    uint64_t v = 0; for (int i=0;i<8;i++) v |= uint64_t(b[p+i]) << (i*8); p += 8; return v;
}
void register_web_model_patches() {
    if (!g_host || !g_host->world.register_vfs_override || !g_host->world.unregister_vfs_override) {
        log_msg(PENGVIN_LOG_WARN, "webshooters: host has no VFS override API; web geometry patches unavailable");
        return;
    }
    const std::filesystem::path file = std::filesystem::path(view(g_host->mod_dir)) / "vfs" / "web.patch";
    std::ifstream in(file, std::ios::binary);
    if (!in) { log_msg(PENGVIN_LOG_WARN, "webshooters: vfs/web.patch not found; simple line-web fallback will be used"); return; }
    std::vector<uint8_t> b((std::istreambuf_iterator<char>(in)), {});
    try {
        if (b.size() < 8 || std::memcmp(b.data(), "LCP1", 4) != 0) throw 1;
        size_t p = 4; const uint32_t count = u32(b, p);
        if (count > 256) throw 1;
        std::vector<uint64_t> handles;
        for (uint32_t i=0; i<count; ++i) {
            const uint16_t path_len = u16(b, p);
            if (!path_len || path_len > 4096 || p + path_len > b.size()) throw 1;
            std::string path(reinterpret_cast<const char*>(b.data()+p), path_len); p += path_len;
            const uint64_t offset = u64(b, p);
            const uint32_t len = u32(b, p);
            if (len > (64u << 20) || p + 64ull + len > b.size()) throw 1;
            p += 64; // old and new SHA-256 digests; install.sh verifies the target build before enabling this mod.
            const uint8_t* data = b.data() + p; p += len;
            if (path != "levels.rpf") throw 1;
            const uint64_t h = g_host->world.register_vfs_override(g_host->world.ctx, utf8(path), offset, data, len);
            if (!h) {
                for (uint64_t registered : handles) g_host->world.unregister_vfs_override(g_host->world.ctx, registered);
                throw 1;
            }
            handles.push_back(h);
        }
        if (p != b.size()) {
            for (uint64_t registered : handles) g_host->world.unregister_vfs_override(g_host->world.ctx, registered);
            throw 1;
        }
        std::lock_guard<std::mutex> lock(g_mutex);
        g_vfs_handles.insert(g_vfs_handles.end(), handles.begin(), handles.end());
        log_msg(PENGVIN_LOG_INFO, "webshooters: registered " + std::to_string(handles.size()) + " levels.rpf VFS patches");
    } catch (...) {
        log_msg(PENGVIN_LOG_ERROR, "webshooters: invalid web.patch or PengVIn refused a VFS patch; no complete web-model patch set was installed");
    }
}
void shutdown_mod(uintptr_t) {
    g_stopped.store(true);
    if (g_host && g_host->events.unsubscribe && g_ready_subscription) {
        g_host->events.unsubscribe(g_host->events.ctx, g_ready_subscription);
        g_ready_subscription = 0;
    }
    if (g_host && g_host->world.unregister_vfs_override) {
        std::lock_guard<std::mutex> lock(g_mutex);
        for (uint64_t h : g_vfs_handles) g_host->world.unregister_vfs_override(g_host->world.ctx, h);
        g_vfs_handles.clear();
    }
    log_msg(PENGVIN_LOG_INFO, "webshooters: unloaded");
    g_host = nullptr;
}
}

extern "C" __attribute__((visibility("default"))) bool pengvin_mod_entry(
    const pengvin_host_api_t* host, pengvin_mod_callbacks_t* callbacks) {
    if (!host || !callbacks || host->abi_version != PENGVIN_MOD_ABI_VERSION ||
        host->size < sizeof(pengvin_host_api_t) || callbacks->size < sizeof(pengvin_mod_callbacks_t)) return false;
    g_host = host;
    g_stopped.store(false);
    callbacks->user = 0;
    callbacks->tick = nullptr;
    callbacks->overlay = nullptr;
    callbacks->on_key = nullptr;
    callbacks->on_mouse = nullptr;
    callbacks->on_gamepad = nullptr;
    callbacks->shutdown = shutdown_mod;
    log_msg(PENGVIN_LOG_INFO, "webshooters: PengVIn native bridge loaded");
    register_web_model_patches();
    if (host->events.subscribe) {
        g_ready_subscription = host->events.subscribe(host->events.ctx, PENGVIN_UTF8_LIT("vise:ready"), on_vise_ready, 0);
    }
    register_scripts();
    return true;
}
