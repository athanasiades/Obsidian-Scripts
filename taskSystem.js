module.exports = async (params) => { 
console.log("Starting...");
console.log(params);
const o=params.app.workspace.getActiveFile();
if(!o) return void new Notice("No active file.");
console.log("Found active file: ",o.basename);
const timestamp = Date.now().toString();
const oglink = "\[\["+o.basename+"\#\^"+timestamp+"\]\] \=\>";
const hdr = "\#\#\# \[\["+o.basename+"\]\]";

const dateOffset = await params.quickAddApi.inputPrompt("What is the planned date offset?");
const planned_date = moment().add(dateOffset,'day').format("YYYY-MM-DD - dddd");
const planned_date_short = moment().add(dateOffset,'day').format("YYYY-MM-DD");

let  producer = await who(params,"Who is the producer?");
console.log("after producer");

let  consumer = await who(params,"Who is the consumer?");
console.log("after consumer");

let recurrance = await isRecuring(params);
console.log("after recurrance");

let p_time = await selectTime(params);
console.log("after p_time");

console.log("producer" + producer);
console.log("consumer " + consumer);
console.log("oglink: " + oglink);
console.log("timestamp: " + timestamp);
console.log("planned_date: " + planned_date);
console.log("hdr: " + hdr);
console.log("recurrance: " + recurrance);
console.log("p_time: " + p_time);

params.variables["timestamp"] = timestamp;
params.variables["producer"] = producer;
params.variables["consumer"] = consumer;
params.variables["oglink"] = oglink; 
params.variables["planned_date"]= planned_date; 
params.variables["planned_date_short"]= planned_date_short; 
params.variables["hdr"] = hdr;
params.variables["recurrance"] = recurrance;
params.variables["p_time"] = p_time;

};


async function who(params,hdr) {
    let person ="";
    console.log("inside who");

    someone = await params.quickAddApi.inputPrompt(hdr);
 
    if (someone == "Nick") {
        person = "\<font color=\"#7fff00\"\>Nick\<\/font\> \=\>";
    } else {
        person = "\<font color=\"#00ffff\"\>"+someone+"\<\/font\> \=\>";
    }
    return person;
}

async function isRecuring(params){
    const b_switch = await params.quickAddApi.yesNoPrompt("Is it recurring?");
    if (b_switch) {
        const howOften = someone = await params.quickAddApi.inputPrompt("When does it happen?");
        return "\%\%end\%\% \=\> on 🔁 "+howOften;
    } else {
        return " on ";
      
    }
}

async function selectTime(params) {
    const tm= moment().subtract(30, 'minutes').format('H:mm')+ " - " + moment().format('H:mm');
    console.log("loging time... "+tm);
    const rr =  await params.quickAddApi.inputPrompt("Select period in the day",tm,tm);
    console.log("loging time... "+rr);
    return rr + " => ";
}