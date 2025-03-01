module.exports =  {
    setParams,
    timeStamp,
    setSomeoneClr,
    who,
    chooseStatus,
    captureTask,
    taskBrakeDown,
    selectExcersize,
    people: people,
    outcomeThis: outcomeThis,
    symbolThis: symbolThis,
    freeWeightExercises: freeWeightExercises,
    aerobicWorkOut: aerobicWorkOut,
};

// function to track excercising 
async function selectExcersize(params) {
    let input = "";
    const wa = await params.quickAddApi.yesNoPrompt("Is this weights?");
    if (wa) {
        // log strength training 
        input = await params.quickAddApi.suggester(freeWeightExercises, freeWeightExercises);
        await params.quickAddApi.executeChoice('log strength', { exercise: input });
    } else {
        // log cardio workout 
        input = await params.quickAddApi.suggester(aerobicWorkOut, aerobicWorkOut);
        await params.quickAddApi.executeChoice('log cardio', {exercise:input});
    }

}

function setParams(params,producer,consumer,result)  {
    if (producer !== undefined ) {
        params.variables["Originator"] = producer;
    }
    if (consumer !== undefined ) {
        params.variables["Recipient"] = consumer;
    }
    if (result !== undefined ) {
        params.variables["Result"] = result;
    }
}

 function timeStamp() {
    return moment().format('YYYY-MM-DD H:mm');
}

 function setSomeoneClr (someone,outcome) {
    if (someone == "Nick") {
        person = "\<font color=\"#7fff00\"\>Nick\<\/font\>";
    } else {
        if (outcome) {
            person = "\<font color=\"#ffff00\"\>"+someone+"\<\/font\>";
        } else {
            person = "\<font color=\"#00ffff\"\>"+someone+"\<\/font\>";
        }
    }
    return person;
}

 async function who(params, ppl, outcome) {
    let person ="";
    const someone = await params.quickAddApi.suggester(ppl,ppl);
    
    return setSomeoneClr(someone,outcome);
}

 async function chooseStatus(params){
    const choosenStatus = await params.quickAddApi.suggester(outcomeThis,symbolThis);
    params.variables["choosenStatus"] = outcomeNxt[symbolNxt.indexOf(choosenStatus)];
    params.variables["choosenStatusSymbol"] = choosenStatus;

}

 async function captureTask(params){
    const tsk = await params.quickAddApi.utility.getClipboard();
    params.variables["tasks"] = tsk;
}

 async function taskBrakeDown(params){
    
    await captureTask(params);
    const str = params.variables["tasks"];
    const tskParts = str.split("=>");
    const result = tskParts[1];
    const consumer = tskParts[2].slice(tskParts[2].indexOf("<"),tskParts[2].lastIndexOf(">")+1) ;
    const producer =  tskParts[0].slice(tskParts[0].indexOf("<"),tskParts[0].lastIndexOf(">")+1) ;
    setParams(params,producer,consumer,result);
 
}

const people = ["?","Nick","Atul","Shruti","Thomas H.", "Tara M.","Comms_HWE", "Comms_HQA", "Comms_FWE", "Comms_FQA","Comms_Mech", "Metering_HWE", "Metering_HQA", "Metering_FWE", "Metering_FQA","Metering_Mech", 
    "SW","PO","PQE","PdM","PjM","SIT","IT","PMO", "Sys Arch", "IND HR", "NAM HR", "IND HR", "IND HWE", "IND HQA","ANZ HWE", "ANZ HQA","S5 MCM0","GAD-IVM","GAD-GLA","GSFWv1","GSFWv2" ];
    

const outcomeThis = ["IN PROGRESS \/ STATUS", "CANCELLED", "DONE", "POSTPONE", "IMPORTANT \/ MONITOR", "QUESTION \/ FOLLOW UP", "REVIEW"];
const symbolThis  = ["\[\/\]", "\[\-\]", "\[x\]", "\[\>\]", "\[\!\]", "\[\?\]","\[r\]"];

const freeWeightExercises = [
"Squats",
"Lunges",
"Romanian Deadlifts",
"Dumbbell Step - Ups",
"Dumbbell Reverse Lunges",
"Dumbbell Goblet Squats",
"Deadlifts",
"Bent - Over Rows",
"Dumbbell Pullovers",
"Dumbbell Bent - Over Rows",
"Dumbbell Renegade Rows",
"Bench Press",
"Dumbbell Flyes",
"Dumbbell Bench Press",
"Overhead Press",
"Shoulder Press",
"Arnold Press",
"Dumbbell Lateral Raises",
"Dumbbell Front Raises",
"Dumbbell Reverse Flyes",
"Dumbbell Shoulder Press",
"Bicep Curls",
"Tricep Extensions",
"Dumbbell Hammer Curls",
"Dumbbell / EZ Bar Skull Crushers",
"Russian Twists",
"Dumbbell Farmer’s Walk",
"Shrugs",
"Calf Raises"
];

const aerobicWorkOut = [
"Walk",
"Dance",
"Swim"
];

























