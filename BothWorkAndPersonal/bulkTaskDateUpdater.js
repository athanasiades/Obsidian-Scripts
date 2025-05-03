module.exports = async (params) => {
   
   
    let modifiedText ="";
    let modifiedText2 = "";
    let newText = [];
    // Get the currently selected text
    let selectedText = await params.quickAddApi.utility.getClipboard();
    console.log(" Selected Text \n \n " + selectedText);
    if (!selectedText) {
        await params.quickAddApi.infoDialog("No text selected!");
        return;
    }

    // Ask the user for a new date
    const dateOffset = await params.quickAddApi.inputPrompt("Enter the number of days to shift the date from " + moment().format("YYYY-MM-DD") + ":");
    console.log("Date offset: " + dateOffset);
  
    if (!dateOffset) {
        await params.quickAddApi.infoDialog("Date offset is unspecified. Operation cancelled.");
        return;
    }

    const lines = selectedText.split("\n");
    const dateScheduledRegex = /📅\s{0,2}\d{4}-\d{2}-\d{2}/g;
    const dateDueRegex = /⏳\s{0,2}\d{4}-\d{2}-\d{2}/g;

    const newDate = moment().add(dateOffset,'days').format("YYYY-MM-DD");
  
    lines.forEach((line, index) => {
        const test = line.match(/^- \[ \]/gm);
        console.log(test );
        if (typeof test !== 'undefined' && test !== null) { // change the task if it is not completed or cancelled, otherwise leave it as it is 
            modifiedText = replaceDate("Due", newDate, dateDueRegex, "⏳" + newDate, line); //change the due date if a new one was supplied otherwise return the same
            modifiedText2 = replaceDate("Scheduled", newDate, dateScheduledRegex, "📅" + newDate, modifiedText); //change the schedule date if a new one was supplied otherwise return the same
            newText[newText.length] = modifiedText2; // append to preserve the order
        } else {
            newText[newText.length] = line;
        }
    });

    // Replace the selected text with the modified text
    await params.quickAddApi.utility.setClipboard(newText.join("\n"));
}

function replaceDate(type,newDate,findRegExp,replaceRegExp,line){

    if (newDate) {
        
        modifiedLine = line.replace(findRegExp, replaceRegExp);
        console.log(type + " modified date \n \n " + modifiedLine);
        return modifiedLine;
    } else {
        console.log(type + " date was not modified. New date was not provided. \n \n " + modifiedText);
        return line;
    }

}
