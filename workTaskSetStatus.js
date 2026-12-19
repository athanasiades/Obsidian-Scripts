// =============================================================================
// workTaskSetStatus.js
// QuickAdd Macro Script
// -----------------------------------------------------------------------------
// PURPOSE:
//   Sets the status on a work task by capturing it from the active note,
//   injecting a timestamp into the task line, and breaking it down into
//   component variables for downstream template or logging steps.
//
// BEHAVIOR:
//   - Imports captureTask, taskBrakeDown, and timeStamp from a shared
//     utility functions file (Athanasiades/Outputs/Scripts/utilityFunctions.js)
//   - Calls captureTask(params) to read and store the task into params.variables["tasks"]
//   - Injects a timestamp at character position 6 of the task string
//   - Calls taskBrakeDown(params) to parse the task string into component variables
//
// USAGE:
//   Trigger via a QuickAdd Macro as part of a task status-update workflow.
//   Requires utilityFunctions.js to export: captureTask, taskBrakeDown, timeStamp.
//
// INPUTS:
//   params.variables["tasks"] — populated by captureTask()
//
// OUTPUTS:
//   params.variables["completedTask"] — task string with timestamp injected
//   Additional variables set by taskBrakeDown() (implementation in utilityFunctions.js)
// =============================================================================

// Move the task with the correct status to the end of the file 
module.exports = async (params) =>  {
let {captureTask, taskBrakeDown, timeStamp } = await import('Athanasiades/Outputs/Scripts/utilityFunctions.js');
await captureTask(params);
params.variables["completedTask"] = params.variables["tasks"].slice(0,6) + timeStamp() + params.variables["tasks"].slice(6);
await taskBrakeDown(params);
}
