# Puts the web shooters' models into GTA VI's own files, in place. Every spot is checked first, the original bytes go to web_shooters.undo.
param([Parameter(Mandatory)][string]$Game,[Parameter(Mandatory)][string]$Patch,[switch]$Uninstall,[switch]$Check)
$ErrorActionPreference='Stop'
$big=Join-Path $Game 'levels.rpf'; if(-not $Check -and (Test-Path -LiteralPath $big)){ try { ([IO.File]::Open($big,'Open','Read','None')).Dispose() } catch { throw 'Close GTA VI first.' } }
$undo=Join-Path $Game 'web_shooters.undo'; $sha=[Security.Cryptography.SHA256]::Create()
function Hex($b){ [BitConverter]::ToString($b) }
function ReadList($path,$isUndo){
  $r=New-Object IO.BinaryReader([IO.File]::OpenRead($path)); $l=@()
  try { if([Text.Encoding]::ASCII.GetString($r.ReadBytes(4)) -ne 'LCP1'){ throw "$path is damaged." }
    $n=$r.ReadUInt32(); for($i=0;$i -lt $n;$i++){ $k=$r.ReadUInt16(); $f=[Text.Encoding]::UTF8.GetString($r.ReadBytes($k)); $o=$r.ReadUInt64(); $c=$r.ReadUInt32()
      $l+=[pscustomobject]@{File=$f;Off=[int64]$o;Len=[int]$c;Old=(Hex $r.ReadBytes(32));New=(Hex $r.ReadBytes(32));Data=$r.ReadBytes([int]$c)} } } finally { $r.Dispose() }
  return ,$l }
$list=ReadList $Patch; $open=@{}
try {
  foreach($f in ($list.File | Select-Object -Unique)){ $p=Join-Path $Game $f; if(-not (Test-Path -LiteralPath $p)){ throw "$f is missing." }
    $acc=if($Check){[IO.FileAccess]::Read}else{[IO.FileAccess]::ReadWrite}; $open[$f]=New-Object IO.FileStream($p,[IO.FileMode]::Open,$acc,[IO.FileShare]::ReadWrite) }
  function Grab($e){ $s=$open[$e.File]; if($s.Length -lt $e.Off+$e.Len){ return ,(New-Object byte[] 0) }; [void]$s.Seek($e.Off,0); $b=New-Object byte[] $e.Len; $g=0; while($g -lt $e.Len){ $q=$s.Read($b,$g,$e.Len-$g); if($q -le 0){break}; $g+=$q }; return ,$b }
  $cur=@(); $o=0;$n=0;$x=0
  foreach($e in $list){ $b=Grab $e; $h=Hex $sha.ComputeHash($b); $cur+=,$b; if($h -eq $e.Old){$o++}elseif($h -eq $e.New){$n++}else{$x++} }
  Write-Host "web models: $($list.Count) spots, $o original, $n already in, $x unknown"
  if($Check){ return }
  if($Uninstall){
    if(-not (Test-Path -LiteralPath $undo)){ if($n -eq 0){ Write-Host 'Web models are not installed.'; return }; throw 'web_shooters.undo is missing, the web models cannot be taken out.' }
    $u=ReadList $undo; foreach($e in $u){ if((Hex $sha.ComputeHash($e.Data)) -ne $e.Old){ throw 'web_shooters.undo is damaged, nothing was changed.' } }
    foreach($e in $u){ $s=$open[$e.File]; [void]$s.Seek($e.Off,0); $s.Write($e.Data,0,$e.Len) }
    foreach($s in $open.Values){ $s.Flush($true) }
    foreach($e in $u){ if((Hex $sha.ComputeHash((Grab $e))) -ne $e.Old){ throw 'Check after writing failed, run the uninstall again.' } }
    Remove-Item -LiteralPath $undo; Write-Host 'Original models are back.' -ForegroundColor Green; return
  }
  if($x){ throw 'These game files are a different version (or changed by another mod), so the web models were not put in. Nothing was changed.' }
  if($n -eq $list.Count){ Write-Host 'Web models are already in.'; return }
  if(-not (Test-Path -LiteralPath $undo)){
    if($n){ throw 'Some web models are in already but there is no undo file. Nothing was changed.' }
    $t="$undo.tmp"; $fs=[IO.File]::Create($t); $w=New-Object IO.BinaryWriter($fs)
    $w.Write([Text.Encoding]::ASCII.GetBytes('LCP1')); $w.Write([uint32]$list.Count)
    for($i=0;$i -lt $list.Count;$i++){ $e=$list[$i]; $k=[Text.Encoding]::UTF8.GetBytes($e.File); $w.Write([uint16]$k.Length); $w.Write($k); $w.Write([uint64]$e.Off); $w.Write([uint32]$e.Len); $hh=$sha.ComputeHash($cur[$i]); $w.Write($hh); $w.Write($hh); $w.Write([byte[]]$cur[$i]) }
    $w.Flush(); $fs.Flush($true); $w.Dispose()
    $v=ReadList $t; for($i=0;$i -lt $v.Count;$i++){ if((Hex $sha.ComputeHash($v[$i].Data)) -ne $list[$i].Old){ throw 'The undo file did not write correctly, nothing was changed.' } }
    Move-Item -LiteralPath $t $undo
  }
  foreach($e in $list){ $s=$open[$e.File]; [void]$s.Seek($e.Off,0); $s.Write($e.Data,0,$e.Len) }
  foreach($s in $open.Values){ $s.Flush($true) }
  foreach($e in $list){ if((Hex $sha.ComputeHash((Grab $e))) -ne $e.New){ throw 'Check after writing failed, run it again.' } }
  Write-Host "Web models are in ($($list.Count) spots). The originals are kept in web_shooters.undo." -ForegroundColor Green
} finally { foreach($s in $open.Values){ $s.Dispose() } }
