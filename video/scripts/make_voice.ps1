# Generates one WAV per narration line with the built-in Windows speech engine (offline).
# Usage (from video/):  powershell -ExecutionPolicy Bypass -File scripts/make_voice.ps1
param([string]$Narration = "narration.json", [string]$OutDir = "public/voice/raw")

Add-Type -AssemblyName System.Speech
$cfg = Get-Content -Raw -Encoding UTF8 $Narration | ConvertFrom-Json
New-Item -ItemType Directory -Force $OutDir | Out-Null

$fmt = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(44100, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)

foreach ($scene in $cfg.scenes) {
  foreach ($line in $scene.lines) {
    $synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
    $path = Join-Path (Resolve-Path $OutDir) ($line.id + ".wav")
    $synth.SetOutputToWaveFile($path, $fmt)
    $ssml = "<speak version=`"1.0`" xmlns=`"http://www.w3.org/2001/10/synthesis`" xml:lang=`"en-US`">" +
            "<voice name=`"$($cfg.voice)`"><prosody rate=`"$($cfg.rate)`">$($line.spoken)</prosody></voice></speak>"
    $synth.SpeakSsml($ssml)
    $synth.SetOutputToNull()
    $synth.Dispose()
    Write-Output ("{0}: {1}" -f $line.id, $path)
  }
}
