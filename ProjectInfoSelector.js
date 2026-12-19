// =============================================================================
// ProjectInfoSelector.js
// QuickAdd Macro Script
// -----------------------------------------------------------------------------
// PURPOSE:
//   Presents a project suggester that maps human-readable project names to
//   their corresponding billing/charge codes. Sets both the selected code and
//   project name as QuickAdd variables for use in downstream templates or
//   capture steps.
//
// BEHAVIOR:
//   - Displays a suggester showing project names; returns the associated code
//   - Looks up the project name by index to pair it with the selected code
//   - Stores results in params.variables["code"] and params.variables["project"]
//
// USAGE:
//   Trigger via a QuickAdd Macro as part of a time-logging or task-creation flow.
//   Update the project/code arrays to match current active projects and codes.
//
// INPUTS:  None (all via interactive suggester prompt)
// OUTPUTS:
//   params.variables["code"]    — billing/charge code string (e.g., "22071")
//   params.variables["project"] — project name string (e.g., "GAD-IVM")
// =============================================================================

module.exports = async (params) => { 

const scriptName = "projectInforSelector";
console.log("Starting "+ scriptName +" ...");

let res = await projectCodeSuggester(params);


console.log("Completed "+ scriptName );

};



async function projectCodeSuggester(params) {
    const project = ["Training","Admin","Meetings","GAD-IVM","GCFWr2","Team","Shruti","Atul","GAD-GLA",
                     "GAD-PQM","WiFi Diagnostics","TEPCO S2 Sup SW","MDMS 7.0","App Mngr 1.1","TS9.1"];
    const code = ["10992","10996","10997","22071","24080","23046","24063","24063.","24063..","24062","24072","24017","24074","24076", "24088" ];

    const cod = await params.quickAddApi.suggester(project,code);
    
    const idx = code.indexOf(cod);
    console.log("code selected "+ cod +" of index: "+idx + " project: " + project[idx]);
  
    params.variables["code"] = cod;
    params.variables["project"] = project[idx];
    return 0;
}
