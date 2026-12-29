param([Parameter(ValueFromRemainingArguments)] [string[]]$Arguments)
$ErrorActionPreference='Stop'
& python "$PSScriptRoot/amr.py" @Arguments
exit $LASTEXITCODE
