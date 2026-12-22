// One emote item -> <out>\<Emote Name>\ :
//   <sequence>.psa (ActorX, one per animation of the montage), <montage>.json, <icon>.png, <music>.wav,
//   Props\ (meshes + textures, not used by the wheel yet), moving.txt (emotes you can walk with), export_info.txt
using System.Diagnostics;
using System.Text.RegularExpressions;
using CUE4Parse.FileProvider;
using CUE4Parse.UE4.Assets.Exports;
using CUE4Parse.UE4.Assets.Exports.Animation;
using CUE4Parse.UE4.Assets.Exports.Sound;
using CUE4Parse.UE4.Assets.Exports.Texture;
using CUE4Parse.UE4.Objects.Core.i18N;
using CUE4Parse.UE4.Objects.UObject;
using CUE4Parse_Conversion;
using CUE4Parse_Conversion.Options;
using CUE4Parse_Conversion.Sounds;
using Newtonsoft.Json;

namespace FortniteExport;

static class EmoteExport
{
    static readonly Regex ObjRef = new(@"""ObjectName"":\s*""(\w+)'([^""']+)'""\s*,\s*""ObjectPath"":\s*""([^""]+)""", RegexOptions.Compiled);
    static readonly Regex AssetPath = new(@"""AssetPathName"":\s*""([^""]+)""", RegexOptions.Compiled);
    static readonly List<string> Info = new();

    static void Note(string s) { Console.WriteLine("  " + s); Info.Add(s); }

    // VIRTUAL ITEMS: dances that are no emote item (Boogie Bomb: GA_DanceGrenade_Stun plays Emote_DG_Disco_M on
    // the victim, UpperBody slot = the legs keep walking) -> name, montage, icon, music given here; exported like an emote
    static readonly Dictionary<string, (string name, string montage, string icon, string[] music, bool moving, string[] meshes)> Virtual = new(StringComparer.OrdinalIgnoreCase)
    {
        ["EID_LC_BoogieBomb"] = ("Boogie Bomb", "/Game/Animation/Game/MainPlayer/Emotes/Emote_DG_Disco_M.Emote_DG_Disco_M",
            "/Game/UI/Foundation/Textures/Icons/Athena/T-T-Icon-BR-SM-Athena-DanceGrenade-L.T-T-Icon-BR-SM-Athena-DanceGrenade-L",
            new[] { "/Game/Athena/Sounds/DanceGrenade/music_dancegrenade_loop.music_dancegrenade_loop", "/Game/Sounds/Fort_Music/Dance/dance_soldier_clap.dance_soldier_clap" }, true,
            new[] { "/Game/Environments/Sets/Concert/Meshes/DiscoBallBody.DiscoBallBody" }), // + clap (sequence notifies), disco ball (NS_DiscoBall mesh)
    };

    public static void Run(DefaultFileProvider p, string eid, string outRoot)
    {
        bool isVirtual = Virtual.TryGetValue(eid, out var vi);
        var itemPath = isVirtual ? null : Program.FindEmote(p, eid);
        var item = isVirtual ? null : p.LoadPackage(Fix(itemPath!)).GetExports().First(e => e.ExportType.Contains("ItemDefinition"));
        var name = isVirtual ? vi.name : item!.GetOrDefault<FText>("ItemName")?.Text ?? item.GetOrDefault<FText>("DisplayName")?.Text ?? item.Name; // mod items use DisplayName
        var safe = string.Concat(name.Select(c => Path.GetInvalidFileNameChars().Contains(c) ? '_' : c)).Trim().TrimEnd('.');
        var dir = Path.Combine(outRoot, safe);
        if (Directory.Exists(dir)) Directory.Delete(dir, true);
        Directory.CreateDirectory(dir);
        Info.Clear();
        Note($"{eid} = \"{name}\" ({(isVirtual ? "virtual item" : item!.ExportType)}) -> {dir}");

        // item JSON → montage + icon paths
        var itemJson = isVirtual ? "[]" : Program.ExportsJson(p, itemPath!);
        if (isVirtual && vi.moving) { File.WriteAllLines(Path.Combine(dir, "moving.txt"), new[] { "moving=1", "speed=", "forwardOnly=1" }); Note("moving emote (virtual item)"); }
        var montagePath = isVirtual ? vi.montage : AssetOf(itemJson, "Animation") ?? AssetOf(itemJson, "AnimationFemaleOverride") /* Dai Dai: female-only item */ ?? throw new Exception("item has no Animation (montage)");
        var iconPath = isVirtual ? vi.icon : AssetOf(itemJson, "LargeIcon") ?? AssetOf(itemJson, "Icon") ?? AssetOf(itemJson, "LargePreviewImage") ?? AssetOf(itemJson, "SmallPreviewImage");
        // TRAVERSAL: the item says whether the emote may be walked with and how fast (cm/s). A field equal to
        // the class default is left out of the cooked file (Summer has no WalkForwardSpeed) -> "speed=" stays empty.
        {
            var it = Newtonsoft.Json.Linq.JArray.Parse(itemJson).FirstOrDefault(t => ((string?)t["Type"] ?? "").Contains("ItemDefinition"))?["Properties"];
            bool moving = (bool?)it?["bMovingEmote"] ?? false;
            if (moving)
            {
                var spd = it?["WalkForwardSpeed"]; bool fwd = (bool?)it?["bMoveForwardOnly"] ?? false;
                File.WriteAllLines(Path.Combine(dir, "moving.txt"), new[] { "moving=1", $"speed={(spd == null ? "" : ((double)spd).ToString(System.Globalization.CultureInfo.InvariantCulture))}", $"forwardOnly={(fwd ? 1 : 0)}" });
                Note($"moving emote: WalkForwardSpeed {(spd == null ? "(class default)" : spd.ToString())}, forward only {fwd}");
            }
        }
        var montagePkg = montagePath.Split('.')[0];
        var montageJson = JsonConvert.SerializeObject(p.LoadPackage(Fix(montagePkg)).GetExports(), Formatting.Indented);
        var montageName = montagePkg.Split('/').Last();
        File.WriteAllText(Path.Combine(dir, montageName + ".json"), montageJson);
        Note($"montage {montagePkg}");

        var tmp = Path.Combine(Path.GetTempPath(), "fnexport_" + Guid.NewGuid().ToString("N")[..8]);
        try
        {
            // ---- anim sequences used by the montage
            // only the montage's slot-track segments (Go Cat Go also references crouch poses + the pet's anim in notifies)
            // by SLOT, not by name - "FullBody" = the standing anim(s), "FullBodyInMotion" = the traversal anim
            // played while moving (Back On 74: FullBody = Emote_Ringer_CMM_Static, InMotion = Emote_Ringer_CMM; Summer:
            // InMotion = *_CMM_Traversal; Billy Bounce: *_traverse). The traversal one is saved as <name>_Traversal.psa.
            var seqs = new List<string>(); var trav = new List<string>(); var addv = new List<string>(); var travLen = new Dictionary<string, double>(StringComparer.OrdinalIgnoreCase);
            foreach (var mont in Newtonsoft.Json.Linq.JArray.Parse(montageJson).Where(t => (string?)t["Type"] == "AnimMontage"))
            {
                var slots = (mont["Properties"]?["SlotAnimTracks"] as Newtonsoft.Json.Linq.JArray) ?? new Newtonsoft.Json.Linq.JArray();
                bool hasFullBody = slots.Any(sl => ((string?)sl["SlotName"] ?? "").Equals("FullBody", StringComparison.OrdinalIgnoreCase));
                foreach (var slot in slots)
                {
                    var sname = (string?)slot["SlotName"] ?? "";
                    bool inMotion = sname.Contains("InMotion", StringComparison.OrdinalIgnoreCase);
                    // (Hoop Master): additive layers (AdditiveCorrective: the hoop's prop-bone motion) -> additive\*.psa
                    if (sname.Contains("Additive", StringComparison.OrdinalIgnoreCase))
                    {
                        foreach (var seg in slot["AnimTrack"]?["AnimSegments"] ?? new Newtonsoft.Json.Linq.JArray())
                            if (seg["AnimReference"] is Newtonsoft.Json.Linq.JObject ar && ((string?)ar["ObjectName"])?.StartsWith("AnimSequence'") == true)
                                addv.Add(Regex.Replace((string)ar["ObjectPath"]!, @"\.\d+$", "") + "." + ((string)ar["ObjectName"]!).Split('\'')[1]);
                        continue;
                    }
                    if (!inMotion && hasFullBody && !sname.Equals("FullBody", StringComparison.OrdinalIgnoreCase)) continue; // other slots (face etc.)
                    foreach (var seg in slot["AnimTrack"]?["AnimSegments"] ?? new Newtonsoft.Json.Linq.JArray())
                    {
                        var r = seg["AnimReference"];
                        if (r == null || r.Type != Newtonsoft.Json.Linq.JTokenType.Object) continue;
                        var on = (string?)r["ObjectName"]; var opath = (string?)r["ObjectPath"];
                        if (on == null || opath == null || !on.StartsWith("AnimSequence'")) continue;
                        (inMotion ? trav : seqs).Add(Regex.Replace(opath, @"\.\d+$", "") + "." + on.Split('\'')[1]);
                        if (inMotion) travLen[trav[^1]] = Math.Max(travLen.GetValueOrDefault(trav[^1]), ((double?)seg["AnimEndTime"] ?? 0) - ((double?)seg["AnimStartTime"] ?? 0));
                    }
                }
            }
            seqs = seqs.Distinct(StringComparer.OrdinalIgnoreCase).ToList(); trav = trav.Distinct(StringComparer.OrdinalIgnoreCase).Except(seqs, StringComparer.OrdinalIgnoreCase).ToList();
            if (seqs.Count == 0) { seqs = trav; trav = new List<string>(); } // montage with only an in-motion slot
            if (seqs.Count == 0) throw new Exception("montage references no AnimSequence");
            foreach (var s in seqs) Note($"anim {s}");
            Export(p, seqs, tmp, "psa", dir);
            foreach (var a in addv.Distinct()) { Note($"additive anim {a} -> additive\\"); Export(p, new[] { a }, tmp, "psa", Path.Combine(dir, "additive")); }
            // (I Am Evil Homer: InMotion = Intro 0.53 s + Loop 7.13 s; the intro alone gave a 0-ms walking clip
            // that froze Arthur) -> the LONGEST in-motion segment is the moving clip
            if (trav.Count > 1) trav = trav.OrderByDescending(t => travLen.GetValueOrDefault(t)).ToList();
            if (trav.Count > 0)
            {
                Note($"traversal anim {trav[0]} (slot FullBodyInMotion)");
                var tdir = Path.Combine(tmp, "trav");
                Export(p, new[] { trav[0] }, tmp, "psa", tdir);
                var tf = Directory.GetFiles(tdir, "*.psa").FirstOrDefault();
                if (tf != null)
                {
                    var stem = Path.GetFileNameWithoutExtension(tf);
                    var outName = Regex.IsMatch(stem, "_travers", RegexOptions.IgnoreCase) ? stem : stem + "_Traversal";
                    File.Copy(tf, Path.Combine(dir, outName + ".psa"), true);
                    // tell the converter which psa is the moving clip (Go Cat Go names ALL its clips "traversal")
                    var mvTxt = Path.Combine(dir, "moving.txt");
                    if (File.Exists(mvTxt)) File.AppendAllText(mvTxt, "traversalPsa=" + outName + ".psa" + Environment.NewLine);
                }
            }

            // ---- icon
            if (iconPath != null)
            {
                Note($"icon {iconPath.Split('.')[0]}");
                Export(p, new[] { iconPath }, tmp, "png", dir);
            }

            // ---- props (StaticMeshProp / SkeletalMeshProp of the montage's SpawnProp notifies)
            var props = Refs(montageJson).Where(r => r.cls is "StaticMesh" or "SkeletalMesh").Select(r => r.path).Distinct().ToList();
            if (props.Count > 0)
            {
                var pdir = Path.Combine(dir, "Props");
                Directory.CreateDirectory(pdir);
                foreach (var m in props) Note($"prop {m}");
                Export(p, props, tmp, "*", pdir, materials: true);
                // (Summer / EID_DragRace hula hoop): skeletal props can carry their OWN animation
                // (SkeletalMeshPropAnimation = a montage) → its sequence as Props\<mesh>.psa (same timeline as the emote)
                foreach (var sp in Newtonsoft.Json.Linq.JArray.Parse(montageJson).Where(t => (string?)t["Type"] == "FortAnimNotifyState_SpawnProp"))
                {
                    var pr = sp["Properties"]; var meshRef = pr?["SkeletalMeshProp"]; var animRef = pr?["SkeletalMeshPropAnimation"];
                    if (meshRef == null || animRef == null || animRef.Type != Newtonsoft.Json.Linq.JTokenType.Object) continue;
                    var meshName = ((string?)meshRef["ObjectName"])?.Split('\'')[1];
                    var animPkg = Regex.Replace((string?)animRef["ObjectPath"] ?? "", @"\.\d+$", "");
                    if (meshName == null || animPkg == "") continue;
                    var pmJson = JsonConvert.SerializeObject(p.LoadPackage(Fix(animPkg)).GetExports(), Formatting.None);
                    var pseq = new List<string>();
                    foreach (var mont in Newtonsoft.Json.Linq.JArray.Parse(pmJson).Where(t => (string?)t["Type"] == "AnimMontage"))
                        foreach (var slot in mont["Properties"]?["SlotAnimTracks"] ?? new Newtonsoft.Json.Linq.JArray())
                            foreach (var seg in slot["AnimTrack"]?["AnimSegments"] ?? new Newtonsoft.Json.Linq.JArray())
                            {
                                var r = seg["AnimReference"];
                                if (r?.Type != Newtonsoft.Json.Linq.JTokenType.Object) continue;
                                var on = (string?)r["ObjectName"]; var opath = (string?)r["ObjectPath"];
                                if (on != null && opath != null && on.StartsWith("AnimSequence'")) pseq.Add(Regex.Replace(opath, @"\.\d+$", "") + "." + on.Split('\'')[1]);
                            }
                    // (Sad Trombone): the prop anim can be a plain AnimSequence, not a montage
                    if (pseq.Count == 0 && ((string?)animRef["ObjectName"])?.StartsWith("AnimSequence'") == true)
                        pseq.Add(animPkg + "." + ((string?)animRef["ObjectName"])!.Split('\'')[1]);
                    if (pseq.Count == 0) continue;
                    var tdir = Path.Combine(tmp, "propanim_" + meshName);
                    Export(p, new[] { pseq[0] }, tmp, "psa", tdir);
                    var psa = Directory.GetFiles(tdir, "*.psa").FirstOrDefault();
                    if (psa != null) { File.Copy(psa, Path.Combine(pdir, meshName + ".psa"), true); Note($"prop anim {pseq[0]} -> Props\\{meshName}.psa"); }
                }
            }

            // virtual items: extra meshes (not SpawnProp notifies) -> Props folder
            if (isVirtual && vi.meshes != null && vi.meshes.Length > 0)
            {
                var pdir = Path.Combine(dir, "Props"); Directory.CreateDirectory(pdir);
                foreach (var m in vi.meshes) Note($"extra prop {m}");
                Export(p, vi.meshes, tmp, "*", pdir, materials: true);
            }

            // ---- music
            var waves = isVirtual ? vi.music.ToList() : FindMusic(p, montageJson, montageName, name);
            foreach (var w in waves) SaveWav(p, w, dir);
            if (waves.Count == 0) Note("WARNING: no music found");
        }
        finally { try { Directory.Delete(tmp, true); } catch { } }

        File.WriteAllLines(Path.Combine(dir, "export_info.txt"), Info);
        Console.WriteLine($"done: {dir}");
        foreach (var f in Directory.GetFiles(dir, "*", SearchOption.AllDirectories)) Console.WriteLine($"    {new FileInfo(f).Length,10:N0}  {Path.GetRelativePath(dir, f)}");
    }

    // (Get Lucky): plugins one folder deeper (GameFeatures/FM/<plugin>) aren't in the provider's mount table
    static string Fix(string s) => Regex.Replace(s, "^/SparksCosmetics/", "FortniteGame/Plugins/GameFeatures/FM/SparksCosmetics/Content/");

    static string? AssetOf(string json, string property)
    {
        var m = Regex.Match(json, "\"" + Regex.Escape(property) + @"""\s*:\s*\{\s*""AssetPathName""\s*:\s*""([^""]+)""");
        if (m.Success && !string.IsNullOrEmpty(m.Groups[1].Value) && m.Groups[1].Value != "None") return m.Groups[1].Value;
        // hard object reference (mod items): { "ObjectName": "Texture2D'Name'", "ObjectPath": "Pkg/Path.0" }
        var h = Regex.Match(json, "\"" + Regex.Escape(property) + @"""\s*:\s*\{\s*""ObjectName""\s*:\s*""[^']*'([^']+)'""\s*,\s*""ObjectPath""\s*:\s*""([^""]+)""");
        return h.Success ? Regex.Replace(h.Groups[2].Value, @"\.\d+$", "") + "." + h.Groups[1].Value : null;
    }

    // (class, object path "/Pkg/Path.Name") of every object reference in an FModel-style JSON
    static IEnumerable<(string cls, string path)> Refs(string json)
    {
        foreach (Match m in ObjRef.Matches(json))
        {
            var cls = m.Groups[1].Value; var obj = m.Groups[2].Value; var path = m.Groups[3].Value;
            var pkg = Regex.Replace(path, @"\.\d+$", "");
            var leaf = obj.Contains(':') ? obj.Split(':').Last() : obj;
            yield return (cls, pkg + "." + leaf);
        }
        foreach (Match m in AssetPath.Matches(json)) yield return ("?", m.Groups[1].Value);
    }

    // export objects through CUE4Parse's ExportSession (ActorX meshes/anims, PNG textures) and collect files of <ext>
    internal static void Export(DefaultFileProvider p, IEnumerable<string> objectPaths, string tmp, string ext, string dest, bool materials = false)
    {
        var run = Path.Combine(tmp, Guid.NewGuid().ToString("N")[..6]);
        var session = new ExportSession();
        foreach (var op in objectPaths)
        {
            var obj = p.LoadPackageObject(Fix(op));
            session.Add(obj);
        }
        var options = new ExportOptions(EMeshFormat.ActorX, exportMaterials: materials, textureFormat: ETextureFormat.Png, socketFormat: ESocketFormat.None);
        var results = session.RunAsync(run, options).GetAwaiter().GetResult();
        foreach (var r in results.Where(r => !r.Success)) Note($"WARNING export failed {r.ObjectPath}: {r.Error?.Message}");
        Directory.CreateDirectory(dest);
        foreach (var f in Directory.GetFiles(run, "*", SearchOption.AllDirectories))
        {
            var e = Path.GetExtension(f).TrimStart('.').ToLowerInvariant();
            if (ext != "*" && e != ext) continue;
            if (ext == "*" && e is not ("psk" or "pskx" or "png")) continue;
            File.Copy(f, Path.Combine(dest, Path.GetFileName(f)), true);
        }
    }

    // ---------------------------------------------------------------- music
    // 1) sound assets referenced by the montage (EmoteSound notifies → MetaSoundSource / SoundCue), followed up to 3
    //    packages deep to their SoundWaves; 2) fallback for old emotes (Floss: no reference): SoundWaves under a
    //    Sounds/Emotes folder whose name shares a token with the montage / emote name and contains "music".
    static List<string> FindMusic(DefaultFileProvider p, string montageJson, string montageName, string emoteName)
    {
        var waves = new List<string>();
        var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var queue = new Queue<(string pkg, int depth)>();
        foreach (var r in Refs(montageJson))
            if (r.cls == "SoundWave" || IsSoundClass(r.cls))
                Enqueue(r);
        void Enqueue((string cls, string path) r)
        {
            if (r.cls == "SoundWave") { if (seen.Add(r.path)) waves.Add(r.path); return; }
            var pkg = r.path.Split('.')[0];
            if (seen.Add(pkg)) queue.Enqueue((pkg, 0));
        }
        while (queue.Count > 0)
        {
            var (pkg, depth) = queue.Dequeue();
            string json;
            try { json = JsonConvert.SerializeObject(p.LoadPackage(Fix(pkg)).GetExports(), Formatting.None); }
            catch (Exception e) { Note($"(sound {pkg}: {e.Message})"); continue; }
            Note($"sound {pkg}");
            foreach (var r in Refs(json))
            {
                if (r.cls == "SoundWave") { if (seen.Add(r.path)) waves.Add(r.path); continue; }
                if (depth < 3 && IsSoundClass(r.cls))
                {
                    var sp = r.path.Split('.')[0];
                    if (seen.Add(sp)) queue.Enqueue((sp, depth + 1));
                }
            }
        }
        // filler waves of the cue templates (5_seconds_silence) are never the music
        waves = waves.Where(w => !Regex.IsMatch(w.Split('/').Last(), "silence", RegexOptions.IgnoreCase)).ToList();
        // only music: drop SFX one-shots when music-looking waves exist
        // tier 1: music-named waves (Fazbear Band also has SFX_Intro/SFX_Loop foley waves); tier 2: loop/intro-named
        var music = waves.Where(w => Regex.IsMatch(w.Split('/').Last(), @"music|musc|mus_|(^|[_.])mx_|_mx(_|$)" /* eastern_bloc_musc_setup_D */, RegexOptions.IgnoreCase)
                                     && !Regex.IsMatch(w.Split('/').Last(), "sfx|foley", RegexOptions.IgnoreCase)).ToList();
        if (music.Count == 0) music = waves.Where(w => Regex.IsMatch(w.Split('/').Last(), "loop|intro|_lp|start" /* Evil Homer IP_*_Start */, RegexOptions.IgnoreCase)
                                                      && !Regex.IsMatch(w.Split('/').Last(), "sfx|foley", RegexOptions.IgnoreCase)).ToList();
        // (Get Schwifty: cue = Emote_RuckusMini_Intro + looping "Emote_RuckusMini"): only intro/start names
        // survived -> also keep the other non-SFX waves (the loop's name carries no "loop")
        if (music.Count > 0 && music.All(w => Regex.IsMatch(w.Split('/').Last(), "intro|start", RegexOptions.IgnoreCase)))
            music.AddRange(waves.Where(w => !music.Contains(w) && !Regex.IsMatch(w.Split('/').Last(), "sfx|foley|clap", RegexOptions.IgnoreCase)));
        if (music.Count > 0) waves = music;
        if (waves.Count == 0)
        {
            var tokens = Tokens(montageName).Concat(Tokens(emoteName)).Where(t => t.Length >= 4).Distinct(StringComparer.OrdinalIgnoreCase).ToList();
            // every meaningful word of the file name must match an emote word (prefix either way: griddles ~ griddle),
            // so "athena_emote_floss_music" qualifies for Floss but "Emote_WindmillFloss_Music_04" does not
            bool Matches(string file)
            {
                var words = Tokens(Path.GetFileNameWithoutExtension(file))
                    .Where(w => !Regex.IsMatch(w, @"^(\d+|sc|cue|mss|mx|1p|3p|loop|intro|outro|lp|sfx|music|mus|sounds?|ver|v\d+)$", RegexOptions.IgnoreCase) && w.Length >= 3).ToList();
                return words.Count > 0 && words.All(w => tokens.Any(t => Math.Abs(w.Length - t.Length) <= 2 /* Disco must not match Disconnect */ && (w.StartsWith(t, StringComparison.OrdinalIgnoreCase) || t.StartsWith(w, StringComparison.OrdinalIgnoreCase))));
            }
            var cands = p.Files.Keys.Where(k => k.EndsWith(".uasset", StringComparison.OrdinalIgnoreCase) && k.Contains("/Sounds/", StringComparison.OrdinalIgnoreCase)
                    && k.Contains("Emote", StringComparison.OrdinalIgnoreCase) && Regex.IsMatch(Path.GetFileName(k), "music", RegexOptions.IgnoreCase)
                    && Matches(k))
                .Select(k => k[..^7]).Distinct(StringComparer.OrdinalIgnoreCase).ToList();
            foreach (var c in cands)
            {
                try
                {
                    int before = waves.Count;
                    foreach (var o in p.LoadPackage(Fix(c)).GetExports())
                        if (o.ExportType == "SoundWave") waves.Add(c + "." + o.Name);
                    // (Disco Fever): a matched CUE holds no wave itself -> its wave players' SoundWave assets
                    if (waves.Count == before)
                        foreach (Match am in AssetPath.Matches(Program.ExportsJson(p, c)))
                        {
                            var wp = am.Groups[1].Value.Split('.')[0];
                            try { foreach (var o in p.LoadPackage(Fix(wp)).GetExports()) if (o.ExportType == "SoundWave") waves.Add(wp + "." + o.Name); } catch { }
                        }
                }
                catch { }
            }
            if (waves.Count > 0) Note($"music by name match ({string.Join(", ", tokens)})");
        }
        return waves.Distinct(StringComparer.OrdinalIgnoreCase).ToList();
    }

    // newer emotes reference their cue as class EmoteMusic / EmoteMusic3P (SC_EmoteMusic_January_Bop)
    static bool IsSoundClass(string cls) => (cls.Contains("Sound", StringComparison.OrdinalIgnoreCase) || cls == "EmoteFoley" /* Neighborly Hang */ || cls.Contains("Music", StringComparison.OrdinalIgnoreCase))
                                            && !cls.Contains("Notify", StringComparison.OrdinalIgnoreCase)
                                            && cls is not ("SoundClass" or "SoundMix" or "SoundAttenuation" or "SoundConcurrency" or "SoundSubmix" or "SoundEffectSourcePresetChain");

    static IEnumerable<string> Tokens(string s) =>
        Regex.Split(Regex.Replace(s, "(?<=[a-z])(?=[A-Z])", "_"), @"[^A-Za-z0-9]+")
            .Where(t => !Regex.IsMatch(t, "^(emote|cmm|m|f|athena|eid|the|music|dance)$", RegexOptions.IgnoreCase));

    internal static void SaveWav(DefaultFileProvider p, string wavePath, string dir)
    {
        UObject obj;
        try { obj = p.LoadPackageObject(Fix(wavePath)); }
        catch (Exception e) { Note($"WARNING music {wavePath}: {e.Message}"); return; }
        obj.Decode(true, out var fmt, out var data);
        if (data == null || string.IsNullOrEmpty(fmt)) { Note($"WARNING music {wavePath}: no audio data ({fmt})"); return; }
        var nameOnly = wavePath.Split('.').Last();
        var tmpIn = Path.Combine(Path.GetTempPath(), Guid.NewGuid().ToString("N") + "." + fmt.ToLowerInvariant());
        var outWav = Path.Combine(dir, nameOnly + ".wav");
        File.WriteAllBytes(tmpIn, data);
        try
        {
            if (fmt.Equals("wav", StringComparison.OrdinalIgnoreCase) || fmt.Equals("pcm", StringComparison.OrdinalIgnoreCase)) { File.Copy(tmpIn, outWav, true); }
            else
            {
                var (exe, own) = Program.Decoder(fmt.ToLowerInvariant());
                var args = own ? $"-i \"{tmpIn}\" -o \"{outWav}\"" : $"-o \"{outWav}\" \"{tmpIn}\"";
                using var proc = Process.Start(new ProcessStartInfo(exe, args) { UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, RedirectStandardError = true })!;
                proc.StandardOutput.ReadToEnd(); proc.StandardError.ReadToEnd(); proc.WaitForExit();
            }
            if (File.Exists(outWav) && new FileInfo(outWav).Length > 44) Note($"music {nameOnly}.wav ({fmt}, {new FileInfo(outWav).Length:N0} B)");
            else Note($"WARNING music {nameOnly}: conversion from {fmt} failed{(fmt == "RADA" ? " (radadec.exe is missing in work\\tools, see README)" : "")}");
        }
        finally { try { File.Delete(tmpIn); } catch { } }
    }
}
