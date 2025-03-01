module.exports = async (params) => { 
console.log("Starting comnmentVars...");




const  producer = await who(params,"Who is the producer?");
console.log("producer" + producer);

const  consumer = await who(params,"Who is the consumer?");
console.log("consumer " + consumer);

const current_status = await statusRes(params);
console.log("current status " + current_status);




params.variables["producer"] = producer;
params.variables["consumer"] = consumer;
params.variables["current_status"] = current_status;


};




async function who(params,hdr) {
    let person ="";
    console.log("inside who");

    someone = await params.quickAddApi.inputPrompt(hdr);
 
    if (someone == "Nick") {
        person = "\<font color=\"#7fff00\"\>Nick\<\/font\>";
    } else {
        person = "\<font color=\"#00ffff\"\>"+someone+"\<\/font\>";
    }
    return person;
}

async function statusRes(params) {
    const statuses = ["DONE", "QUESTION", "IMPORTANT", "CANCELLED", "DEFERRED", "IN PROGRESS", "REVIEW"];
    const sth = await params.quickAddApi.suggester(statuses,statuses);
    return sth;
}

