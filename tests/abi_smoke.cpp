#include "pengvin_mod.h"
#include <cassert>
#include <cstdint>
#include <cstring>
#include <dlfcn.h>
#include <iostream>
#include <string>
static pengvin_event_fn ready_cb=nullptr; static uintptr_t ready_user=0;
static int emits=0, regs=0, unregs=0, subs=0, unsubs=0;
static uint64_t sub(uintptr_t, pengvin_utf8_t, pengvin_event_fn cb, uintptr_t user){ready_cb=cb;ready_user=user;subs++;return 77;}
static bool unsub(uintptr_t,uint64_t h){assert(h==77);unsubs++;return true;}
static bool emit(uintptr_t,pengvin_utf8_t n,pengvin_utf8_t p,uint32_t){std::string name((const char*)n.data,n.len),payload((const char*)p.data,p.len);assert(name=="vise:register_scripts");assert(payload.find("web_swing.luau")!=std::string::npos || payload.find("/scripts")!=std::string::npos);emits++;return true;}
static uint64_t reg_vfs(uintptr_t,pengvin_utf8_t path,uint64_t off,const uint8_t* data,size_t len){std::string p((const char*)path.data,path.len);assert(p=="levels.rpf");assert(off>0);assert(data&&len);regs++;return 1000+regs;}
static bool unreg_vfs(uintptr_t,uint64_t h){assert(h>=1001);unregs++;return true;}
static void logfn(uintptr_t,pengvin_log_level_t,pengvin_utf8_t){}
int main(int argc,char**argv){assert(argc==2);void*h=dlopen(argv[1],RTLD_NOW);if(!h){std::cerr<<dlerror()<<"\n";return 2;}auto entry=(pengvin_mod_entry_fn)dlsym(h,"pengvin_mod_entry");assert(entry);
 pengvin_host_api_t host{};host.abi_version=PENGVIN_MOD_ABI_VERSION;host.size=sizeof(host);host.ctx=1;host.log=logfn;std::string id="webshooters",dir="/mnt/data/webshooters_port";host.mod_id={(const uint8_t*)id.data(),id.size()};host.mod_dir={(const uint8_t*)dir.data(),dir.size()};host.events.subscribe=sub;host.events.unsubscribe=unsub;host.events.emit=emit;host.world.register_vfs_override=reg_vfs;host.world.unregister_vfs_override=unreg_vfs;
 pengvin_mod_callbacks_t cb{};cb.size=sizeof(cb);assert(entry(&host,&cb));assert(emits==1);assert(regs==22);assert(ready_cb);ready_cb(ready_user,{nullptr,0},{nullptr,0});assert(emits==2);cb.shutdown(cb.user);assert(unsubs==1);assert(unregs==22);dlclose(h);std::cout<<"ABI smoke OK: scripts registered twice; 22 VFS overrides registered/unregistered\n";}
