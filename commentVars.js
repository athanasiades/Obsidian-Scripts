// =============================================================================
// commentVars.js
// QuickAdd Macro Script
// -----------------------------------------------------------------------------
// PURPOSE:
//   Captures producer, consumer, and current status values needed to build
//   a formatted comment or update entry on a task or work log line.
//   Sets color-coded HTML font tags for each person and a status label.
//
// BEHAVIOR:
//   - Prompts for a "producer" name; color-codes Nick in green (#7fff00),
//     all others in cyan (#00ffff), wrapped in HTML <font> tags
//   - Prompts for a "consumer" name with the same color-coding logic
//   - Presents a suggester for current status from a fixed list:
//     DONE, QUESTION, IMPORTANT, CANCELLED, DEFERRED, IN PROGRESS, REVIEW
//   - Sets all three values into params.variables for downstream template use
//
// USAGE:
//   Trigger via a QuickAdd Macro as part of a task update or comment workflow.
//   Output variables are typically consumed by a downstream Capture or Template
//   step that inserts the formatted comment line into a note.
//
// INPUTS:  All via interactive prompts (two name inputs + one status suggester)
//
// OUTPUTS:
//   params.variables["producer"]        — HTML-formatted producer name string
//   params.variables["consumer"]        — HTML-formatted consumer name string
//   params.variables["current_status"]  — selected status label string
// =============================================================================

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
