// =============================================================================
// capturePersonalReminder.js
// QuickAdd Macro Script
// -----------------------------------------------------------------------------
// PURPOSE:
//   Captures a personal reminder log entry categorized by area of life
//   (Mental Health, Physical Health, Family Contributions, Relationships,
//   Wealth). Builds a structured front/back text pair for insertion into
//   a daily note or log template via QuickAdd capture.
//
// BEHAVIOR:
//   - Step 1: Prompts the user to select an area of life via suggester
//   - Step 2: Based on the selection, presents a context-specific list of
//     activities/actions; selecting "OTHER" allows free-text entry
//   - Step 3: Prompts for a time period (defaults to last 30 min → now)
//   - Step 4: Prompts for an optional further description
//   - Assembles front_txt (time period) and back_txt (description + tags +
//     common area tags + #Reminder) as " => "-delimited strings
//   - Sets params.variables["front_txt"], ["back_txt"], and ["section_on_page"]
//
// USAGE:
//   Trigger via a QuickAdd Macro. The output variables are consumed by a
//   downstream QuickAdd Capture or Template step that formats the log line.
//
// INPUTS:  All via interactive prompts (area of life, activity, time, description)
//
// OUTPUTS:
//   params.variables["front_txt"]        — time period string (e.g., "9:00 - 9:30 => ")
//   params.variables["back_txt"]         — description + activity tags + common tags + #Reminder
//   params.variables["section_on_page"]  — area of life label for section targeting
// =============================================================================

module.exports = async (params) =>  {
    let inputs = []; // inputs array has the section with area of life 
    let outputs = []; // ouputs array has the corresponding tags for that area
    let common = ""; // common tags per life area
    

   
    //STEP #3:  Determine determine what area of life we are tolog
    const capture =  await params.quickAddApi.suggester([ "Mental Health", "Physical Health", "Family Contributions", "Relationships", "Wealth"]
        , ["Mental Health", "Physical Health", "Family Contributions", "Relationships", "Wealth"]);
    
    // Configure further options bases on the area of life
    switch(capture){
        case "Mental Health":
            inputs = ["OTHER", "Planning", "Tracking", "Organize", "Meditate", "Sleep 7 hours", "Journaling", "Shave", "Take Morning Medication", "Take Afternoon Medication", "Have Fun", "Learn Spanish", "Read a Book"];
            outputs = ["", "#Planning #Organize",  "#Tracking #Organize",  "#Organize","#Meditation #Emotional_Regulation  #Resiliance", "#Sleep #Emotional_Regulation #Resiliance", "#Journaling #Emotional_Regulation #Processing", "#Shaving #Confidence", "#Medication #Morning #Emotional_Regulation #Resiliance #Focus", 
                "#Medication #Afternoon #Emotional_Regulation #Resiliance #Focus", "#Fun #Emotional_Regulation #Mediation #Resiliance ", "#Learn #Spanish", "#Learn #Read"];
            common = " #Mental_Health ";
            //logPage = ["","","","","","","","","Athanasiades/Outputs/Mental Health/Books"];
            params.variables["section_on_page"] = "Mental Health";
            break;
        case "Physical Health":
            inputs = ["OTHER", "Drank Water", "Washed Teeth", "Took Shower", "Weighted Myself","walk an hour", "Log Meal"];
            outputs = ["","#Hydration", "#Hygien #Teeth","#Hygien #Shower", "#Weight_Control", "#Excersize", "#Weight_Control #Log_Meal"];
            common =  " #Physical_Health ";
            //logPage = ["","","","Athanasiades/Outputs/Physical Health/Tracker - Weight.md","Athanasiades/Outputs/Physical Health/Tracker - Exercise.md",""];
            params.variables["section_on_page"] = "Physical Health";
            break;
        case "Family Contributions":
            inputs = ["OTHER", "Let the dog our in the morning", "Let the dog our in the Afternoon", "Feed the Dog Morning" , "Feed the Dog Afternoon", "Wash the Dishes", "Cook", "Grocery Shopping", "Shopping List", "Cleaning"];
            outputs =  ["", "#Dog 1",                         "#Dog 2",                           "#Dog 3",                "#Dog 4",                 "#Cleaning 1",     "#Food 1", "#Food 2",      "#Food 3",      "#Cleaning 2"];
            common =  " #Family ";
            //logPage = ["","","","","","","","",""];
            params.variables["section_on_page"] = "Family Contributions";
            break;
        case "Relationships":
            // TODO: construct these from folders and base lists 
            inputs = ["OTHER", "Zsuzsi", "Dimitri", "Alex","Mother", "Father", "Stefano", "Niko_Lioni", "Thia", "Joe", "Lee", "Daniel", "Chris"];
            outputs = ["","#Zsuzsi #Family", "#Dimitri #Family", "#Alex #Family","#Mother #Family", "#Father #Family" , "#Stefano #BFF","#Niko_Lioni #BFF", "#Thia #Family", "#Joe #Family", "#Lee #Friends", "#Daniel #Friends", "#Chris  #Friends",  ];
            common = " #Mental_Health #Relationships ";
            //logPage =   ["Athanasiades/Outputs/Releationships/Zsuzsi.md", ...];
            params.variables["section_on_page"] = "Relationships";
            break;
        case "Wealth":
            inputs = ["OTHER", "Deposit Rent", "Review Retirement", "Check CD Maturity", "Review Credit Cards", "Make Transfers"];
            outputs = ["","#Rent #Income #425_s_preston #Log", "#Retirement #Family","#Family #Investment #CFG", "#Amex #CapitalOne #Chase #Log #Expenses #Morgage", "#Sofi #Wells_Fargo #Log #Payments" ];        
            common = " #Wealth #Famnily ";
            //logPage = ["Athanasiades/Outputs/Wealth/'Tracker - Monthly Financial Review.md'", ...];
            params.variables["section_on_page"] = "Wealth";
            break;    
    }

    // determnine the metadata that action in the area of life gates
    let choice = await what(params,inputs,outputs, capture);
    const period = await selectTime(params);
    const front_txt = period;
    console.log("front txt "+front_txt);
    const description = await confirm(params,"");
    const back_txt = [description, choice, common, "#Reminder"].join( " => ");
    console.log("end txt"+back_txt);
    params.variables["front_txt"] = front_txt;
    params.variables["back_txt"] = back_txt;
   
};

async function selectTime(params) {
    let rr = "";
    const tm= moment().subtract(30, 'minutes').format('H:mm')+ " - " + moment().format('H:mm');
    console.log("loging time... "+tm);
    rr =  await params.quickAddApi.inputPrompt("Select period in the day",tm,tm);
    console.log("loging time... "+rr);
    if (rr == "" || !rr ) {
        rr  == "NONE";
    } 

    return rr+ " => ";
}

async function confirm(params, str) {
    let txt = "";
    txt =  await params.quickAddApi.wideInputPrompt("Enter further description: ", str,str);
    if (txt==""  || !txt) {
        txt == "NONE";
    }
    console.log("confirm |" + txt+"|");
    return txt;
}

async function what(params,inp, otp, ttl) {
     
    let sth = await params.quickAddApi.suggester(inp,otp);
    if (sth=="") {
        sth = await params.quickAddApi.inputPrompt("Enter your choice of "+ttl+": ");
        sth = "#"+sth;
    }
    console.log("logging something personal: |"+sth+"|");

    
    return sth;  
}
