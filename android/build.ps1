param([string]$Tools="$env:LOCALAPPDATA\IrisBuild")
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$env:JAVA_HOME=(Get-Item "$Tools/jdk-17*").FullName
$env:Path="$env:JAVA_HOME/bin;$Tools/android-15;$env:Path"
$platform="$Tools/android-35/android.jar"
function Invoke-BuildStep {
    $tool,$arguments=$args
    & $tool @arguments
    if ($LASTEXITCODE -ne 0) { throw "Failed $tool" }
}
if (!(Test-Path res/raw/greeting.wav)) { throw "Supply res/raw/greeting.wav first" }
$work="out/"+[guid]::NewGuid().ToString()
New-Item -ItemType Directory -Force "$work/classes","$work/dex" | Out-Null
Invoke-BuildStep aapt2 compile --dir res -o "$work/resources.zip"
Invoke-BuildStep aapt2 link -I $platform --manifest AndroidManifest.xml --java $work -o "$work/base.apk" "$work/resources.zip"
$sources=(Get-ChildItem src/*.java).FullName
Invoke-BuildStep javac -encoding UTF-8 --release 8 -cp $platform -d "$work/classes" "$work/vn/iris/offline/R.java" @sources
Invoke-BuildStep jar cf "$work/code.jar" -C "$work/classes" .
Invoke-BuildStep d8.bat --lib $platform --min-api 26 --output "$work/dex" "$work/code.jar"
Invoke-BuildStep jar uf "$work/base.apk" -C "$work/dex" classes.dex
Invoke-BuildStep zipalign -f 4 "$work/base.apk" "$work/aligned.apk"
$key="$Tools/iris-debug.jks"
if (!(Test-Path $key)) {
    Invoke-BuildStep keytool -genkeypair -keystore $key -storepass android -keypass android -alias iris -keyalg RSA -validity 3650 -dname CN=IrisDebug
}
Invoke-BuildStep apksigner.bat sign --ks $key --ks-pass pass:android --out out/Iris-Offline.apk "$work/aligned.apk"
Invoke-BuildStep apksigner.bat verify --verbose out/Iris-Offline.apk
Invoke-BuildStep aapt2 dump permissions out/Iris-Offline.apk
