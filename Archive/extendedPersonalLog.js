

module.exports = async (params) =>  {
    let inputs = []; // inputs array has the section with area of life 
    let outputs = []; // ouputs array has the corresponding tags for that area
    let common = ""; // common tags per life area
    let habitORreminder = "";
    let logPage = []; // containts the location and page of the tracking information not the log

    //STEP #1:  Determine and store the logging time 
    const tm = window.moment().format("HH:mm:ss");

    //STEP #2: Is it a habit or a reminder
    const isHabit = await params.quickAddApi.yesNoPrompt("Is it a habit?");
    if (isHabit) {
        habitORreminder = "#Habit ";
    } else {
        habitORreminder = "#Reminder ";
    }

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
            //logPage =   ["Athanasiades/Outputs/Releationships/Zsuzsi.md", "Athanasiades/Outputs/Releationships/Dimitri.md", "Athanasiades/Outputs/Releationships/Alex.md","Athanasiades/Outputs/Releationships/Mother.md", "Athanasiades/Outputs/Releationships/Father.md", "Athanasiades/Outputs/Releationships/Stefano.md", "Athanasiades/Outputs/Releationships/Niko_Lioni.md", "Athanasiades/Outputs/Releationships/Thia.md", "Athanasiades/Outputs/Releationships/Joe.md", "Athanasiades/Outputs/Releationships/Lee.md", "Athanasiades/Outputs/Releationships/Daniel.md", "Athanasiades/Outputs/Releationships/Chris.md"];
            params.variables["section_on_page"] = "Relationships";
            break;
        case "Wealth":
            inputs = ["OTHER", "Deposit Rent", "Review Retirement", "Check CD Maturity", "Review Credit Cards", "Make Transfers"];
            outputs = ["","#Rent #Income #425_s_preston #Log", "#Retirement #Family","#Family #Investment #CFG", "#Amex #CapitalOne #Chase #Log #Expenses #Morgage", "#Sofi #Wells_Fargo #Log #Payments" ];        
            common = " #Wealth #Famnily ";
            //logPage = ["Athanasiades/Outputs/Wealth/'Tracker - Monthly Financial Review.md'", "Athanasiades/Outputs/Wealth/'Tracker - Yearly Financial Review.md'", "Tracker - Yearly Financial Review", "Tracker - Monthly Financial Review", "Tracker - Monthly Financial Review"];
            params.variables["section_on_page"] = "Wealth";
            break;    
    }

    // determnine the metadata that action in the area of life gates
    let choice = await what(params,inputs,outputs);
    const txt = tm + choice + common + habitORreminder;
    console.log(txt);
    params.variables["text_loged"] = await confirm(params,txt);
   
};


async function confirm(params, str) {
    let txt = "";
    txt =  await params.quickAddApi.wideInputPrompt("Edit as you see fit", str,str);
    console.log(txt);
    return txt;
}

async function what(params,inp, otp) {
    
    
    let sth = await params.quickAddApi.suggester(inp,otp);
    console.log("logging something personal");

    
    return " " + sth;  
}
