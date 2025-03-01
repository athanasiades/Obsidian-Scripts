module.exports = async (params) => { 
console.log("Starting...");
console.log(params);
const o=params.app.workspace.getActiveFile();
if(!o) return void new Notice("No active file.");
console.log("Found active file: ",o.basename);


const destFile = params.variables["planned_date"] + " \- Daily Task List";
console.log("destFile: "+destFile);

const backlink = " \[\["+destFile +"\#\^"+params.variables["timestamp"]+"\]\] \^"+params.variables["timestamp"];
console.log("backlink: "+backlink);
params.variables["backlink"]=backlink;


};





