<#
  outlook_setup.ps1  -  classic Outlook (COM)
  Creates, for one project:
    * Inbox sub-folder named <ProjectName>
    * Category named <ProjectName> with a random non-grey colour
    * Rule 1: sent by me + subject has ID / [ID / [ID]  -> categorise, stop processing more rules
    * Rule 2: NOT sent by me + same subject test        -> categorise, flag for follow-up today, stop
  Prints a single line:  RESULT:{"ok":true,"messages":[...]}   or  RESULT:{"ok":false,"error":"..."}
#>
param(
    [Parameter(Mandatory = $true)][string]$ProjectName,
    [Parameter(Mandatory = $true)][string]$ProjectId,
    [Parameter(Mandatory = $true)][string]$MyEmail,
    [string]$StoreMatch = '',
    [switch]$AlsoSendRule
)

$ErrorActionPreference = 'Stop'
$messages = New-Object System.Collections.Generic.List[string]

function Emit($obj) { Write-Output ('RESULT:' + ($obj | ConvertTo-Json -Compress -Depth 5)) }

try {
    $outlook = New-Object -ComObject Outlook.Application
    $ns = $outlook.GetNamespace('MAPI')

    # ---- pick the store (mailbox) -------------------------------------------------
    $store = $null
    if ($StoreMatch) {
        foreach ($s in $ns.Stores) {
            if ($s.DisplayName -like "*$StoreMatch*") { $store = $s; break }
        }
    }
    if (-not $store) { $store = $ns.DefaultStore }
    $messages.Add("mailbox: $($store.DisplayName)")

    # ---- 1) Inbox sub-folder --------------------------------------------------------
    $inbox = $store.GetDefaultFolder(6)   # olFolderInbox
    $folder = $null
    foreach ($f in $inbox.Folders) { if ($f.Name -eq $ProjectName) { $folder = $f; break } }
    if ($folder) { $messages.Add('Inbox folder already existed') }
    else { $null = $inbox.Folders.Add($ProjectName); $messages.Add('Inbox folder created') }

    # ---- 2) category with random non-grey colour -----------------------------------
    # OlCategoryColor: 1 Red 2 Orange 3 Peach 4 Yellow 5 Green 6 Teal 7 Olive 8 Blue 9 Purple
    # 10 Maroon 11 Steel 12 DarkSteel 13 Gray 14 DarkGray 15 Black 16 DarkRed 17 DarkOrange
    # 18 DarkPeach 19 DarkYellow 20 DarkGreen 21 DarkTeal 22 DarkOlive 23 DarkBlue 24 DarkPurple 25 DarkMaroon
    # Excluded: 11-15 (steel/grey/black shades look grey).
    $palette = @(1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25)
    $color = $palette | Get-Random
    $cat = $null
    foreach ($c in $ns.Categories) { if ($c.Name -eq $ProjectName) { $cat = $c; break } }
    if ($cat) { $messages.Add('category already existed') }
    else { $null = $ns.Categories.Add($ProjectName, $color); $messages.Add("category created (color $color)") }

    # ---- 3) rules --------------------------------------------------------------------
    $subjectTests = @($ProjectId, "[$ProjectId", "[$ProjectId]")
    $rules = $store.GetRules()

    function RuleExists($rules, $n) {
        foreach ($r in $rules) { if ($r.Name -eq $n) { return $true } }
        return $false
    }
    function SetSubject($rule, $tests) {
        $rule.Conditions.Subject.Text = [string[]]$tests
        $rule.Conditions.Subject.Enabled = $true
    }

    # Rule 1 - from me
    $n1 = "$ProjectId - from me"
    if (RuleExists $rules $n1) { $messages.Add('rule 1 already existed') }
    else {
        $r1 = $rules.Create($n1, 0)    # olRuleReceive
        $null = $r1.Conditions.From.Recipients.Add($MyEmail)
        $null = $r1.Conditions.From.Recipients.ResolveAll()
        $r1.Conditions.From.Enabled = $true
        SetSubject $r1 $subjectTests
        $r1.Actions.AssignToCategory.Categories = [string[]]@($ProjectName)
        $r1.Actions.AssignToCategory.Enabled = $true
        $r1.Actions.Stop.Enabled = $true
        $messages.Add('rule 1 created')
    }

    # Rule 2 - from anyone else
    $n2 = "$ProjectId - from others"
    if (RuleExists $rules $n2) { $messages.Add('rule 2 already existed') }
    else {
        $r2 = $rules.Create($n2, 0)
        SetSubject $r2 $subjectTests
        $null = $r2.Exceptions.From.Recipients.Add($MyEmail)
        $null = $r2.Exceptions.From.Recipients.ResolveAll()
        $r2.Exceptions.From.Enabled = $true
        $r2.Actions.AssignToCategory.Categories = [string[]]@($ProjectName)
        $r2.Actions.AssignToCategory.Enabled = $true
        $r2.Actions.MarkAsTask.MarkInterval = 0      # olMarkToday
        $r2.Actions.MarkAsTask.Enabled = $true
        $r2.Actions.Stop.Enabled = $true
        $messages.Add('rule 2 created')
    }

    # Optional: same as rule 1 but for mail I send (olRuleSend)
    if ($AlsoSendRule) {
        $n3 = "$ProjectId - sent by me (outgoing)"
        if (-not (RuleExists $rules $n3)) {
            $r3 = $rules.Create($n3, 1)    # olRuleSend
            SetSubject $r3 $subjectTests
            $r3.Actions.AssignToCategory.Categories = [string[]]@($ProjectName)
            $r3.Actions.AssignToCategory.Enabled = $true
            $r3.Actions.Stop.Enabled = $true
            $messages.Add('send rule created')
        }
    }

    $rules.Save($false)
    $messages.Add('rules saved')
    Emit @{ ok = $true; messages = @($messages) }
}
catch {
    Emit @{ ok = $false; error = ($_.Exception.Message) }
    exit 1
}
