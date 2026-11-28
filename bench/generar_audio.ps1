# Genera los audios de prueba con la voz en español de Windows (Microsoft Sabina).
# Uso: powershell -File bench/generar_audio.ps1
# Requiere FFmpeg en el PATH. Los audios no se suben a Git: se regeneran con este script.

$ErrorActionPreference = "Stop"
$aqui = Split-Path -Parent $MyInvocation.MyCommand.Path
$salida = Join-Path $aqui "audios"
New-Item -ItemType Directory -Force $salida | Out-Null

Add-Type -AssemblyName System.Speech
$voz = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voz.SelectVoice("Microsoft Sabina Desktop")
$voz.SetOutputToWaveFile((Join-Path $salida "base.wav"))
$voz.Speak([IO.File]::ReadAllText((Join-Path $aqui "referencia.txt"), [Text.Encoding]::UTF8))
$voz.Dispose()

Push-Location $salida
ffmpeg -v error -y -i base.wav -ac 1 -ar 16000 base16.wav
ffmpeg -v error -y -f lavfi -t 30 -i "anullsrc=r=16000:cl=mono" silencio.wav
"file 'base16.wav'`nfile 'base16.wav'`nfile 'base16.wav'" | Set-Content -Encoding ascii lista.txt
"file 'base16.wav'`nfile 'silencio.wav'`nfile 'base16.wav'`nfile 'silencio.wav'`nfile 'base16.wav'`nfile 'silencio.wav'" | Set-Content -Encoding ascii lista_pausas.txt

# 1. Limpio: el texto leído tres veces (4,6 min)
ffmpeg -v error -y -f concat -safe 0 -i lista.txt -c copy limpio.wav
# 2. Con ruido rosa de fondo
ffmpeg -v error -y -i limpio.wav -f lavfi -i "anoisesrc=color=pink:amplitude=0.06:sample_rate=16000" `
  -filter_complex "[0][1]amix=inputs=2:duration=first:normalize=0" -ac 1 -ar 16000 ruido.wav
# 3. Con silencios de 30 s entre lecturas (6,1 min), como una clase con pausas
ffmpeg -v error -y -f concat -safe 0 -i lista_pausas.txt -c copy pausas.wav

Remove-Item base.wav, base16.wav, silencio.wav, lista.txt, lista_pausas.txt
Pop-Location
Write-Host "Audios listos en $salida"
