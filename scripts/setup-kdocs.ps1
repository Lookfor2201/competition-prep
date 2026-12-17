[CmdletBinding()]
param(
    [switch]$Install,
    [switch]$Connect,
    [string]$InstallerPath,
    [string]$SkillScriptDirectory = $PSScriptRoot,
    [ValidatePattern('^\d+\.\d+\.\d+$')]
    [string]$Version = '2.9.0'
)

$ErrorActionPreference = 'Stop'

function Find-KdocsCli {
    $command = Get-Command kdocs-cli -CommandType Application -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($command) { return $command.Source }
    foreach ($root in @($env:LOCALAPPDATA, [Environment]::GetFolderPath('UserProfile'))) {
        if (!$root) { continue }
        foreach ($relative in @('.local/bin/kdocs-cli.exe', 'kdocs-cli/bin/kdocs-cli.exe')) {
            $path = Join-Path $root $relative
            if (Test-Path -LiteralPath $path -PathType Leaf) { return $path }
        }
    }
}

$cliPath = Find-KdocsCli
if (!$cliPath -and !$Install) {
    throw '未找到 kdocs-cli。使用 -Install 安装，或将已经安装的官方 CLI 加入 PATH。'
}

if (!$cliPath) {
    $bashCommand = Get-Command bash.exe -CommandType Application -ErrorAction SilentlyContinue |
        Where-Object { $_.Source -match '[\\/]Git[\\/]' } | Select-Object -First 1
    $gitBash = if ($bashCommand) { $bashCommand.Source } else {
        Join-Path $env:ProgramFiles 'Git/bin/bash.exe'
    }
    if (!(Test-Path -LiteralPath $gitBash -PathType Leaf)) {
        throw '此安装入口需要 Git for Windows 的 Git Bash。也可按金山文档官方说明安装 CLI 后重新检查。'
    }

    $temporaryInstaller = !$InstallerPath
    if ($temporaryInstaller) {
        $InstallerPath = Join-Path ([IO.Path]::GetTempPath()) ('kdocs-setup-' + [guid]::NewGuid() + '.sh')
    } else {
        $InstallerPath = (Resolve-Path -LiteralPath $InstallerPath).Path
    }
    $previousVersion = $env:KDOCS_CLI_VERSION
    try {
        if ($temporaryInstaller) {
            Invoke-WebRequest -Uri 'https://raw.githubusercontent.com/kdocs-app/kdocs-skill/master/scripts/setup.sh' `
                -OutFile $InstallerPath -TimeoutSec 30 -UseBasicParsing
        }
        $env:KDOCS_CLI_VERSION = $Version
        & $gitBash $InstallerPath
        if ($LASTEXITCODE -ne 0) {
            throw "官方安装程序退出码为 $LASTEXITCODE。请根据安装输出处理网络或平台兼容性问题。"
        }
    } finally {
        $env:KDOCS_CLI_VERSION = $previousVersion
        if ($temporaryInstaller -and (Test-Path -LiteralPath $InstallerPath)) {
            Remove-Item -LiteralPath $InstallerPath
        }
    }

    $userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
    if ($userPath) { $env:Path = $env:Path + [IO.Path]::PathSeparator + $userPath }
    $cliPath = Find-KdocsCli
    if (!$cliPath) {
        throw '安装程序已退出，但未定位到 Windows 可执行的 kdocs-cli。按安装输出将其目录加入 PATH 后重试。'
    }
}

& $cliPath help sheet.get_sheets_info | Out-Null
if ($LASTEXITCODE -ne 0) {
    throw "kdocs-cli 无法加载表格命令帮助，退出码为 $LASTEXITCODE。"
}

if ($Connect) {
    $reference = Get-Content -LiteralPath (Join-Path $SkillScriptDirectory '../references/student-workbook.md') -Raw -Encoding UTF8
    $link = [regex]::Match($reference, 'https://365\.kdocs\.cn/l/[A-Za-z0-9_-]+').Value
    if (!$link) { throw '未找到已配置的金山文档工作簿链接。' }
    $query = @{ url = $link } | ConvertTo-Json -Compress

    function Test-WorkbookConnection {
        $ErrorActionPreference = 'Continue'
        $parameterFile = Join-Path ([IO.Path]::GetTempPath()) ('kdocs-query-' + [guid]::NewGuid() + '.json')
        try {
            [IO.File]::WriteAllText($parameterFile, $query, [Text.UTF8Encoding]::new($false))
            $output = & $cliPath sheet get-sheets-info --file $parameterFile 2>&1
            [pscustomobject]@{ ExitCode = $LASTEXITCODE; Output = ($output | Out-String) }
        } finally {
            Remove-Item -LiteralPath $parameterFile
        }
    }

    $result = Test-WorkbookConnection
    if ($result.ExitCode -ne 0 -and $result.Output -match 'Unauthorized|http_status["\s:]+401|400006') {
        Write-Host '请在 WPS 浏览器页面按提示完成本端首次授权。'
        & $cliPath auth login
        if ($LASTEXITCODE -ne 0) { throw 'WPS 授权未完成，请按提示检查后重试。' }
        $result = Test-WorkbookConnection
    }
    if ($result.ExitCode -ne 0) {
        throw "工作簿读取失败。请检查网络及当前账号对工作簿的访问权限。$([Environment]::NewLine)$($result.Output)"
    }
    Write-Host '连接成功，已读取在线工作簿。后续可直接在 Skill 中发起建档或统计。'
}

Write-Output "KDOCS_CLI=$cliPath"
