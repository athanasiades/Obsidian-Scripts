Attribute VB_Name = "FastTasks"
Option Explicit

#If VBA7 Then
    Private Declare PtrSafe Sub Sleep Lib "kernel32" (ByVal dwMilliseconds As Long)
#Else
    Private Declare Sub Sleep Lib "kernel32" (ByVal dwMilliseconds As Long)
#End If

' Python launcher command and location of the script (config.json sits beside it).
' Change PY_CMD to e.g. "C:\Python314\python.exe" if "py -3.14" does not work on your laptop.
Private Const PY_CMD As String = "py -3.14"
Private Const SCRIPT_PATH As String = "C:\Users\nathanasiades\Vaults\Life\Athanasiades\3.1 Supporting\Scripts\INFRAMARK_Outlook_2_Fast_Task\outlook_to_fast_tasks.py"
Private Const MAX_BATCH As Long = 50        ' safety limit for one click
Private Const START_WAIT_SEC As Long = 20   ' how long to wait for the script to prove it is running

Public Sub SendToClaudeFastTasks()
    Dim obj As Object, sel As Object, i As Long
    Dim ids As String, n As Long
    On Error GoTo Fail

    ' ---- 1. collect every selected email (or the open one)
    If TypeName(Application.ActiveWindow) = "Inspector" Then
        Set obj = Application.ActiveInspector.CurrentItem
        If obj.Class = olMail Then
            ids = obj.EntryID & "|" & obj.Parent.StoreID & vbCrLf
            n = 1
        End If
    Else
        Set sel = Application.ActiveExplorer.Selection
        For i = 1 To sel.Count
            Set obj = sel.Item(i)
            If obj.Class = olMail Then
                ids = ids & obj.EntryID & "|" & obj.Parent.StoreID & vbCrLf
                n = n + 1
            End If
        Next i
    End If

    If n = 0 Then
        MsgBox "Select one or more emails first.", vbExclamation, "Fast Tasks"
        Exit Sub
    End If
    If n > MAX_BATCH Then
        MsgBox "You selected " & n & " emails; the limit is " & MAX_BATCH & " per click.", vbExclamation, "Fast Tasks"
        Exit Sub
    End If
    If n > 1 Then
        If MsgBox("Send " & n & " emails to Claude, one after the other?", vbYesNo + vbQuestion, "Fast Tasks") <> vbYes Then Exit Sub
    End If

    ' ---- 2. hand the list to the script through a small batch file
    Dim fso As Object, dirPath As String, tok As String, bf As String, sf As String
    Set fso = CreateObject("Scripting.FileSystemObject")
    dirPath = Left(SCRIPT_PATH, InStrRev(SCRIPT_PATH, "\"))
    If Not fso.FileExists(SCRIPT_PATH) Then
        MsgBox "Script not found:" & vbCrLf & SCRIPT_PATH & vbCrLf & vbCrLf & "Fix SCRIPT_PATH in the FastTasks macro module.", vbCritical, "Fast Tasks"
        Exit Sub
    End If
    Randomize
    tok = Format(Now, "yyyymmddhhnnss") & Right("000" & CStr(Int(Rnd * 1000)), 3)
    bf = dirPath & "batch-" & tok & ".txt"
    sf = dirPath & "status.txt"

    Dim ts As Object
    Set ts = fso.CreateTextFile(bf, True, False)
    ts.Write ids
    ts.Close
    On Error Resume Next
    If fso.FileExists(sf) Then fso.DeleteFile sf, True
    On Error GoTo Fail

    ' ---- 3. start the script (hidden)
    Dim cmd As String
    cmd = PY_CMD & " """ & SCRIPT_PATH & """ --batch-file """ & bf & """ --token """ & tok & """"
    CreateObject("WScript.Shell").Run cmd, 0, False

    ' ---- 4. make sure it is really running: wait for its heartbeat in status.txt
    Dim t0 As Double, st As String, state As String, seen As Boolean
    t0 = Timer
    Do While Abs(Timer - t0) < START_WAIT_SEC
        st = ReadStatus(fso, sf)
        If InStr(st, "token=" & tok) > 0 Then
            seen = True
            state = GetField(st, "state")
            If state <> "starting" Then Exit Do
        End If
        DoEvents
        Sleep 250
    Loop

    If Not seen Then
        On Error Resume Next
        fso.DeleteFile bf, True
        On Error GoTo Fail
        MsgBox "The Fast Tasks script did not start within " & START_WAIT_SEC & " seconds." & vbCrLf & vbCrLf & _
               "Check that '" & PY_CMD & "' works in a terminal and that pywin32 is installed" & vbCrLf & _
               "(py -3.14 -m pip install -r requirements.txt).", vbCritical, "Fast Tasks"
    ElseIf state = "failed" Then
        MsgBox "Fast Tasks could not run:" & vbCrLf & GetField(st, "message"), vbCritical, "Fast Tasks"
    ElseIf state = "waiting_login" Then
        MsgBox "Claude is not logged in. A login window has opened - log in there." & vbCrLf & _
               "The run continues automatically afterwards.", vbInformation, "Fast Tasks"
    End If
    ' otherwise: running - progress and the result appear as tray notifications
    Exit Sub

Fail:
    MsgBox "Fast Tasks macro error: " & Err.Description, vbCritical, "Fast Tasks"
End Sub

Private Function ReadStatus(fso As Object, path As String) As String
    Dim ts As Object
    On Error Resume Next
    If fso.FileExists(path) Then
        Set ts = fso.OpenTextFile(path, 1, False)
        ReadStatus = ts.ReadAll
        ts.Close
    End If
End Function

Private Function GetField(text As String, fieldName As String) As String
    Dim parts() As String, i As Long, ln As String
    parts = Split(text, vbLf)
    For i = LBound(parts) To UBound(parts)
        ln = Replace(parts(i), vbCr, "")
        If Left(ln, Len(fieldName) + 1) = fieldName & "=" Then
            GetField = Mid(ln, Len(fieldName) + 2)
            Exit Function
        End If
    Next i
End Function
