// Fortnite emote exporter: reads your own Fortnite install and writes an emote's animation, montage, icon and music.
//   FortniteExport find <text>                     emote items (EID_*) whose file name contains <text>
//   FortniteExport export <EID> --out <folder>     <folder>\<Emote Name>\{*.psa, *.json, *.png, *.wav, export_info.txt}
//   FortniteExport files <text>                    any file whose path contains <text>
//   FortniteExport json <package>                  a package as JSON
// Settings: config.json in the repo root (or the file in the environment variable EMOTE_CONFIG).
// Keys and mappings are fetched from aes_url / mappings_url. If that fails, FModel's saved ones are used when FModel is installed.
using System.IO.Compression;
using System.Text.Json;
using CUE4Parse.Compression;
using CUE4Parse.Encryption.Aes;
using CUE4Parse.FileProvider;
using CUE4Parse.MappingsProvider.Usmap;
using CUE4Parse.UE4.Assets.Exports.Texture;
using CUE4Parse.UE4.IO;
using CUE4Parse.UE4.Objects.Core.Misc;
using CUE4Parse.UE4.Versions;
using Newtonsoft.Json;
using Serilog;

namespace FortniteExport;

static class Program
{
    public static string DataDir = "";   // helper files: Oodle, zlib, vgmstream, cached keys and mappings
    static JsonElement Config;
    static readonly bool Debug = Environment.GetEnvironmentVariable("EMOTE_DEBUG") == "1";
    static readonly HttpClient Http = MakeHttp();

    static HttpClient MakeHttp()
    {
        var h = new HttpClient { Timeout = TimeSpan.FromMinutes(5) };
        h.DefaultRequestHeaders.UserAgent.ParseAdd("FortniteExport/1.0");
        return h;
    }

    static int Main(string[] args)
    {
        Log.Logger = new LoggerConfiguration().MinimumLevel.Error().WriteTo.Console(outputTemplate: Debug ? "{Message:lj}{NewLine}{Exception}" : "{Message:lj}{NewLine}").CreateLogger();
        if (args.Length < 2) { Console.WriteLine("usage: FortniteExport take <list> <folder> | find <text> | export <EID> --out <folder> | files <text> | json <package>"); return 1; }
        try
        {
            var provider = OpenFortnite();
            switch (args[0].ToLowerInvariant())
            {
                case "find": foreach (var f in EmoteFiles(provider, args[1]).OrderBy(x => x).Take(200)) Console.WriteLine(f); break;
                case "files": foreach (var f in provider.Files.Keys.Where(k => k.Contains(args[1], StringComparison.OrdinalIgnoreCase)).Distinct().OrderBy(x => x).Take(3000)) Console.WriteLine(f); break;
                case "json": Console.WriteLine(ExportsJson(provider, args[1].Split('.')[0])); break;
                case "raw": { var n = provider.Files.Keys.FirstOrDefault(k => k.EndsWith(args[1], StringComparison.OrdinalIgnoreCase)) ?? throw new Exception("not in this Fortnite version: " + args[1]); File.WriteAllBytes(args[2], provider.SaveAsset(n)); Console.WriteLine(n); break; }
                case "take": // a list of "anim|sound|mesh <file name>" -> <outdir>; what is there already is skipped
                {
                    Directory.CreateDirectory(args[2]); int no = 0;
                    var want = File.ReadAllLines(args[1]).Select(l => l.Split(' ', StringSplitOptions.RemoveEmptyEntries)).Where(l => l.Length == 2 && l[0][0] != '#')
                        .Where(l => !File.Exists(Path.Combine(args[2], l[1] + (l[0] == "anim" ? ".psa" : l[0] == "sound" ? ".wav" : ".pskx")))).ToList();
                    var keys = provider.Files.Keys.Where(k => k.EndsWith(".uasset", StringComparison.OrdinalIgnoreCase)).GroupBy(k => Path.GetFileNameWithoutExtension(k), StringComparer.OrdinalIgnoreCase).ToDictionary(g => g.Key, g => g.First(), StringComparer.OrdinalIgnoreCase);
                    string? Obj(string n) { if (keys.TryGetValue(n, out var k)) return k[..^7] + "." + Path.GetFileNameWithoutExtension(k); no++; Console.WriteLine("  not in this Fortnite version: " + n); return null; }
                    var tmp = Path.Combine(Path.GetTempPath(), "fnexport_take");
                    var anims = want.Where(l => l[0] == "anim").Select(l => Obj(l[1])).OfType<string>().ToList(); if (anims.Count > 0) EmoteExport.Export(provider, anims, tmp, "psa", args[2]);
                    foreach (var s in want.Where(l => l[0] == "sound").Select(l => Obj(l[1])).OfType<string>()) EmoteExport.SaveWav(provider, s, args[2]);
                    var meshes = want.Where(l => l[0] == "mesh").Select(l => Obj(l[1])).OfType<string>().ToList(); if (meshes.Count > 0) EmoteExport.Export(provider, meshes, tmp, "pskx", args[2]);
                    try { Directory.Delete(tmp, true); } catch { }
                    Console.WriteLine($"{want.Count - no} files -> {args[2]}"); break;
                }
                case "export": EmoteExport.Run(provider, args[1], Opt(args, "--out") ?? Path.Combine(WorkDir(), "emote_src")); break;
                default: Console.WriteLine("unknown command " + args[0]); return 1;
            }
            return 0;
        }
        catch (Exception e) { Console.WriteLine("FAILED: " + e.Message); if (Debug) Console.WriteLine(e); return 2; }
    }

    static string? Opt(string[] a, string name) { int i = Array.IndexOf(a, name); return i >= 0 && i + 1 < a.Length ? a[i + 1] : null; }

    // ---------------------------------------------------------------- settings
    static string ConfigFile = "";
    static string Set(string key, string fallback = "") => Config.TryGetProperty(key, out var v) && v.GetString() is { Length: > 0 } s ? s : fallback;
    static string WorkDir() { var w = Set("work", "work"); return Path.IsPathRooted(w) ? w : Path.Combine(Path.GetDirectoryName(ConfigFile)!, w); }

    static void LoadConfig()
    {
        var file = Environment.GetEnvironmentVariable("EMOTE_CONFIG");
        for (var d = new DirectoryInfo(AppContext.BaseDirectory); file == null && d != null; d = d.Parent)
            if (File.Exists(Path.Combine(d.FullName, "config.json"))) file = Path.Combine(d.FullName, "config.json");
        if (file == null || !File.Exists(file)) throw new Exception("config.json not found: copy config.example.json to config.json and fill in your folders");
        ConfigFile = Path.GetFullPath(file); Config = JsonDocument.Parse(File.ReadAllText(file)).RootElement.Clone();
        DataDir = Path.Combine(WorkDir(), "tools"); Directory.CreateDirectory(DataDir);
    }

    // ---------------------------------------------------------------- Fortnite
    static DefaultFileProvider OpenFortnite()
    {
        LoadConfig();
        var paks = Set("fortnite");
        if (!Directory.Exists(paks) || !Directory.EnumerateFiles(paks, "*.utoc").Any())
            throw new Exception($"no Fortnite files in \"{paks}\": set \"fortnite\" in config.json to the folder ...\\Fortnite\\FortniteGame\\Content\\Paks");
        var ue = Enum.Parse<EGame>(Set("unreal_version", "GAME_UE6_0"));
        OodleHelper.Initialize(Path.Combine(DataDir, OodleHelper.OodleFileName));   // both download themselves the first time
        ZlibHelper.Initialize(Path.Combine(DataDir, ZlibHelper.DllName));
        var provider = new DefaultFileProvider(paks, SearchOption.TopDirectoryOnly, true, new VersionContainer(ue, ETexturePlatform.DesktopMobile));
        provider.MappingsContainer = new FileUsmapTypeMappingsProvider(Mappings(), StringComparer.Ordinal);
        // Fortnite streams part of its files from the internet. Their lists alone are several hundred MB, emotes are normally in the installed files.
        var streamed = Set("streamed_files", "no") == "yes"; var chunks = Path.Combine(DataDir, "chunks");
        if (streamed) { Directory.CreateDirectory(chunks); Console.WriteLine("reading the lists of streamed files (the first time this can take many minutes)"); }
        if (streamed) provider.OnDemandOptions = new IoStoreOnDemandOptions
        {
            ChunkHostUri = new Uri("https://egdownload.fastly-edge.com/", UriKind.Absolute),
            Timeout = TimeSpan.FromSeconds(90),
            ChunkCacheDirectory = new DirectoryInfo(chunks),
        };
        provider.Initialize();
        int mounted = provider.SubmitKeys(Keys()); provider.PostMount();
        var odIni = Path.GetFullPath(Path.Combine(paks, @"..\..\..\Cloud\IoStoreOnDemand.ini"));
        if (streamed && File.Exists(odIni))
        {
            var toc = File.ReadAllLines(odIni).Select(l => l.Trim()).FirstOrDefault(l => l.Contains("TocPath"));
            var name = toc?.Split('"').Reverse().Skip(1).FirstOrDefault()?.Split('/').Last();
            var path = name != null ? Path.Combine(Path.GetDirectoryName(odIni)!, name) : null;
            if (path != null && File.Exists(path)) { provider.RegisterVfs(new IoChunkToc(path, provider.Versions)); provider.MountAsync().GetAwaiter().GetResult(); }
        }
        Console.WriteLine($"{mounted} archives mounted, {provider.Files.Count:N0} files");
        if (provider.Files.Count == 0) throw new Exception("nothing could be opened: the keys don't fit this Fortnite version (update Fortnite, or wait until the key list is updated)");
        return provider;
    }

    // { "mainKey": "0x..", "dynamicKeys": [ { "guid": "..", "key": "0x.." } ] }
    static Dictionary<FGuid, FAesKey> Keys()
    {
        var cache = Path.Combine(DataDir, "aes.json"); string? text = null;
        try { text = Http.GetStringAsync(Set("aes_url")).GetAwaiter().GetResult(); File.WriteAllText(cache, text); }
        catch (Exception e)
        {
            Console.WriteLine($"key list not reachable ({e.Message})");
            if (File.Exists(cache)) { text = File.ReadAllText(cache); Console.WriteLine("using the keys from last time"); }
            else if (FModel() is { } f && f.TryGetProperty("AesKeys", out var k)) { text = k.GetRawText(); Console.WriteLine("using FModel's keys"); }
        }
        if (text == null) throw new Exception("no keys: check \"aes_url\" in config.json and your internet connection");
        var root = JsonDocument.Parse(text).RootElement; var r = new Dictionary<FGuid, FAesKey>();
        if (root.TryGetProperty("mainKey", out var m) && m.GetString() is { Length: > 0 } main) r[new FGuid()] = new FAesKey(main);
        if (root.TryGetProperty("dynamicKeys", out var dyn)) foreach (var k in dyn.EnumerateArray()) r[new FGuid(k.GetProperty("guid").GetString()!)] = new FAesKey(k.GetProperty("key").GetString()!);
        return r;
    }

    // { "mappings": { "ZStandard": "https://...usmap" } }
    static string Mappings()
    {
        var dir = Directory.CreateDirectory(Path.Combine(DataDir, "mappings"));
        try
        {
            var root = JsonDocument.Parse(Http.GetStringAsync(Set("mappings_url")).GetAwaiter().GetResult()).RootElement;
            var url = root.GetProperty("mappings").GetProperty("ZStandard").GetString()!;
            var file = Path.Combine(dir.FullName, Path.GetFileName(Uri.UnescapeDataString(new Uri(url).AbsolutePath)));
            if (!File.Exists(file) || new FileInfo(file).Length == 0) { Console.WriteLine($"downloading mappings {Path.GetFileName(file)}"); File.WriteAllBytes(file, Http.GetByteArrayAsync(url).GetAwaiter().GetResult()); }
            return file;
        }
        catch (Exception e)
        {
            var old = dir.GetFiles("*.usmap").Concat(FModelData() is { } d && Directory.Exists(d) ? new DirectoryInfo(d).GetFiles("*.usmap") : []).OrderBy(f => f.LastWriteTime).LastOrDefault();
            if (old == null) throw new Exception($"no mappings ({e.Message}): check \"mappings_url\" in config.json");
            Console.WriteLine($"mappings not reachable ({e.Message}), using {old.Name}"); return old.FullName;
        }
    }

    // FModel is optional: only a fallback for keys, mappings and sound decoders
    static JsonElement? FModelSettings()
    {
        if (Set("use_fmodel", "yes") == "no") return null;
        try { var f = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "FModel", "AppSettings.json"); return File.Exists(f) ? JsonDocument.Parse(File.ReadAllText(f)).RootElement : null; }
        catch { return null; }
    }
    static JsonElement? FModel() => FModelSettings() is { } s && s.TryGetProperty("PerDirectory", out var all) && all.TryGetProperty(Set("fortnite"), out var d) ? d : null;
    static string? FModelData() => FModelSettings() is { } s && s.TryGetProperty("OutputDirectory", out var o) && o.GetString() is { Length: > 0 } dir ? Path.Combine(dir, ".data") : null;

    // a decoder for <format>: <format>dec.exe if you have one (work\tools or FModel's .data folder), else vgmstream
    public static (string exe, bool own) Decoder(string format)
    {
        foreach (var d in new[] { DataDir, FModelData() })
            if (d != null && File.Exists(Path.Combine(d, format + "dec.exe"))) return (Path.Combine(d, format + "dec.exe"), true);
        var dir = Path.Combine(DataDir, "vgmstream"); var exe = Path.Combine(dir, "vgmstream-cli.exe");
        if (!File.Exists(exe))
        {
            Console.WriteLine("downloading vgmstream (github.com/vgmstream/vgmstream)");
            var zip = Path.Combine(DataDir, "vgmstream-win64.zip");
            File.WriteAllBytes(zip, Http.GetByteArrayAsync("https://github.com/vgmstream/vgmstream/releases/latest/download/vgmstream-win64.zip").GetAwaiter().GetResult());
            ZipFile.ExtractToDirectory(zip, dir, true); File.Delete(zip);
        }
        return (exe, false);
    }

    // ---------------------------------------------------------------- emote items
    public static IEnumerable<string> EmoteFiles(DefaultFileProvider p, string text) =>
        p.Files.Keys.Where(k => k.EndsWith(".uasset", StringComparison.OrdinalIgnoreCase) && k.Contains("/EID_", StringComparison.OrdinalIgnoreCase)
                                && Path.GetFileNameWithoutExtension(k).Contains(text, StringComparison.OrdinalIgnoreCase));

    public static string FindEmote(DefaultFileProvider p, string eid)
    {
        var exact = EmoteFiles(p, eid).Where(k => Path.GetFileNameWithoutExtension(k).Equals(eid, StringComparison.OrdinalIgnoreCase)).ToList();
        if (exact.Count == 0) throw new Exception($"{eid}: no such emote (try: find {eid.Replace("EID_", "", StringComparison.OrdinalIgnoreCase)})");
        return exact.OrderBy(k => k.Contains("/Cosmetics/", StringComparison.OrdinalIgnoreCase) ? 0 : 1).First();
    }

    public static string ExportsJson(DefaultFileProvider p, string assetPath) => JsonConvert.SerializeObject(p.LoadPackage(assetPath).GetExports(), Formatting.Indented);
}
