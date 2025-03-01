export function setParams(params,producer,consumer,result)  {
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

export function timeStamp() {
    return moment().format('YYYY-MM-DD H:mm');
}

export function setSomeoneClr (someone,thing) {
    if (someone == "Nick") {
        person = "\<font color=\"#7fff00\"\>Nick\<\/font\>";
    } else {
        if (thing) {
            person = "\<font color=\"#ffff00\"\>"+someone+"\<\/font\>";
        } else {
            person = "\<font color=\"#00ffff\"\>"+someone+"\<\/font\>";
        }
    }
    return person;
}

export async function who(params, ppl, thing) {
    let person ="";
    const someone = await params.quickAddApi.suggester(ppl,ppl);
    
    return setSomeoneClr(someone,thing);
}

export async function chooseStatus(params){
    const choosenStatus = await params.quickAddApi.suggester(outcomeThis,symbolThis);
    params.variables["choosenStatus"] = outcomeNxt[symbolNxt.indexOf(choosenStatus)];
    params.variables["choosenStatusSymbol"] = choosenStatus;

}

export async function captureTask(params){
    const tsk = await params.quickAddApi.utility.getClipboard();
    params.variables["tasks"] = tsk;
}

export async function taskBrakeDown(params){
    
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

