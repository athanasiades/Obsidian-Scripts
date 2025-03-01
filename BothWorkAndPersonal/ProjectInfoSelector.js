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


