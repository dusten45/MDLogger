[CmdletBinding()]
param([switch]$VerifyOnly)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest
if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) {
    throw "Inno Setup provisioning and verification require Windows."
}

$requiredVersion = "6.7.4"
# SHA-256 of the publisher's is-6_7_4 release asset, also in innosetup-6.7.4.exe.issig.
$installerSha256 = "a549929319f9120716677c685535ca4671e4b937b5fdc87e2585f32d8eb30e8c"
$installDir = "C:\Program Files (x86)\Inno Setup 6"
$iscc = Join-Path $installDir "ISCC.exe"

function Assert-InnoPublisher {
    param([string]$Path)

    $signature = Get-AuthenticodeSignature -LiteralPath $Path
    if ($signature.Status -ne 'Valid') {
        throw "Invalid Inno Setup Authenticode signature: $Path ($($signature.Status))"
    }
    $signer = $signature.SignerCertificate.GetNameInfo([Security.Cryptography.X509Certificates.X509NameType]::SimpleName, $false)
    if ($signer -cne 'Pyrsys B.V.') {
        throw "Unexpected Inno Setup signer '$signer': $Path"
    }
}

$scratch = Join-Path ([IO.Path]::GetTempPath()) ("MDLogger-Inno-" + [Guid]::NewGuid())
New-Item -ItemType Directory -Path $scratch | Out-Null
try {
    if (-not $VerifyOnly) {
        # Provision the whole toolset, including the embedded loader and uninstaller;
        # a matching ISCC alone cannot establish which templates are on the runner.
        $tag = 'is-' + $requiredVersion.Replace('.', '_')
        $name = "innosetup-$requiredVersion.exe"
        $installer = Join-Path $scratch $name
        Invoke-WebRequest -UseBasicParsing -Uri "https://github.com/jrsoftware/issrc/releases/download/$tag/$name" -OutFile $installer
        if ((Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash -ine $installerSha256) {
            throw "SHA-256 mismatch for the pinned Inno Setup installer: $name"
        }
        Assert-InnoPublisher $installer
        $setup = Start-Process -FilePath $installer -Wait -PassThru -ArgumentList `
            "/ALLUSERS /SP- /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /RESTARTEXITCODE=3010 /NOCLOSEAPPLICATIONS /DIR=`"$installDir`""
        if ($setup.ExitCode -ne 0) { throw "Inno Setup $requiredVersion installation failed: $($setup.ExitCode)" }
    }

    Assert-InnoPublisher $iscc
    $installedLicense = Join-Path $installDir 'license.txt'
    $retainedLicense = Join-Path $PSScriptRoot '../licenses/desktop/innosetup-6/LICENSE.txt'
    if ((Get-FileHash -LiteralPath $installedLicense).Hash -cne (Get-FileHash -LiteralPath $retainedLicense).Hash) {
        throw "The installed Inno Setup license differs from the retained publisher license."
    }

    # ISCC 6 /? only prints the major version. A compile from stdin reports the
    # loaded ISCmplr.dll version. Confine even /O-'s output-directory cleanup to scratch.
    $probe = @'
[Setup]
AppName=MDLogger compiler probe
AppVersion=1
CreateAppDir=no
Uninstallable=no
'@
    $lines = @($probe | & $iscc '/O-' "/O$scratch" '-')
    if ($LASTEXITCODE -ne 0 -or $lines -cnotcontains 'Inno Setup 6 Command-Line Compiler') {
        throw "Inno Setup 6 compiler probe failed: $iscc (exit $LASTEXITCODE)"
    }
    $banner = @($lines -clike 'Compiler engine version:*')
    if ($banner.Count -eq 0) {
        # Never infer a patch from the pin, a major-only banner or 0.0.0.0 PE metadata.
        $engine = Join-Path $installDir 'ISCmplr.dll'
        Assert-InnoPublisher $engine
        $fileVersion = (Get-Item -LiteralPath $engine).VersionInfo.FileVersion
        if ($fileVersion -cnotin @($requiredVersion, "$requiredVersion.0")) {
            throw "No exact Inno Setup engine banner; ISCmplr.dll FileVersion '$fileVersion' cannot verify $requiredVersion."
        }
        $evidence = "$fileVersion (ISCmplr.dll FileVersion fallback)"
    } else {
        if ($banner.Count -ne 1 -or $banner[0] -cnotmatch '^Compiler engine version: Inno Setup (.+)$' -or $Matches[1] -cne $requiredVersion) {
            throw "Expected Inno Setup $requiredVersion; observed engine banner: $banner"
        }
        $evidence = $Matches[1]
    }
    Write-Host "Verified Inno Setup $evidence at $iscc"
    if ($VerifyOnly) { $evidence }
} finally {
    Remove-Item -LiteralPath $scratch -Recurse -Force
}
