

// Move the task with the correct status to the end of the file 
module.exports = async (params) =>  {
let {captureTask, taskBrakeDown, timeStamp } = await import('Athanasiades/Outputs/Scripts/utilityFunctions.js');
await captureTask(params);
params.variables["completedTask"] = params.variables["tasks"].slice(0,6) + timeStamp() + params.variables["tasks"].slice(6);
await taskBrakeDown(params);
}