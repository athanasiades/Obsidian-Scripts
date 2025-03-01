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
    const newDueDate = await params.quickAddApi.inputPrompt("Enter the new Due date (YYYY-MM-DD):");
    const newScheduledDate = await params.quickAddApi.inputPrompt("Enter the new Scheduled date (YYYY-MM-DD):");
    console.log("Due Date: " + newDueDate + " Scheduled Date: " + newScheduledDate);
  
    if (!newDueDate && !newScheduledDate) {
        await params.quickAddApi.infoDialog("Neither a Due nor a Scheduled date was entered. Operation cancelled.");
        return;
    }

    const lines = selectedText.split("\n");
    const dateScheduledRegex = /📅\s{0,2}\d{4}-\d{2}-\d{2}/g;
    const dateDueRegex = /⏳\s{0,2}\d{4}-\d{2}-\d{2}/g;

    
  
    lines.forEach((line, index) => {
        const test = line.match(/^- \[ \]/gm);
        console.log(test );
        if (typeof test !== 'undefined' && test !== null) { // change the task if it is not completed or cancelled, otherwise leave it as it is 
            modifiedText = replaceDate("Due", newDueDate, dateDueRegex, "⏳" + newDueDate, line); //change the due date if a new one was supplied otherwise return the same
            modifiedText2 = replaceDate("Scheduled", newScheduledDate, dateScheduledRegex, "📅" + newScheduledDate, modifiedText); //change the schedule date if a new one was supplied otherwise return the same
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
