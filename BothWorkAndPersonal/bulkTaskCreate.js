module.exports = async (params) => {
    const { quickAddApi } = params;
    let whenDueStr, preAmble, taskCreRec, taskCom, task = "";
    let tasks = [];
    // Get the current date for the "created" date
    const currentDate = new Date().toISOString().split("T")[0];

    const selectedText = await params.quickAddApi.utility.getClipboard();
    if (!selectedText) {
        console.log("No text provided.");
        return;
    }

    const lines = selectedText.split("\n").filter((line) => line.trim() !== "");
    if (lines.length === 0) {
        console.log("No valid lines found in selection.");
        return;
    } else {
        console.log(lines.length+ " lines found.");
    }
    lines.forEach((line, index) => {
        if (line.startsWith("- [ ] ")) {
            line = line.slice(6).trim(); // Remove the "- [ ] " prefix
        }
    });
    // Parse the first line to extract task metadata
    const recurance = await params.quickAddApi.inputPrompt("Enter the recurrance string. If these are not recurring tacks, leave this empty.");
    if (!recurance) {
        taskCreRec = " ➕" + moment().format("YYYY-MM-DD");
    } else {
        taskCreRec = " %%end%% 🔁 " + recurance + " when done ➕" + moment().format("YYYY-MM-DD");
    }

    const whenDue = await params.quickAddApi.inputPrompt("When they are due or scheduled. This date will be used for both. The default value is today");
    if (whenDue) { 
        whenDueStr = moment().add(whenDue,'d').format("YYYY-MM-DD");
    } else {
        whenDueStr = moment().format("YYYY-MM-DD");
    }

    const completedDate = await params.quickAddApi.inputPrompt("Enter the completion date. If these are not completed tacks, leave this empty.");
    if (!completedDate) {
        preAmble = "- [ ] ";
        taskCom = " ";
    } else {
        preAmble = "- [x] ";
        taskCom = " ✅" + moment().add(completedDate, 'day').format("YYYY-MM-DD HH:mm");
    } 


    // Modify lines into tasks
    lines.forEach((line) => {      
        task = preAmble + line.trim() + taskCreRec + " ⏳" + whenDueStr + " 📅" + whenDueStr + taskCom;
        // Add the completed task to the list of tasks
        tasks[tasks.length] = task;
    });
    
    // take the llist of tasks and after joining the tasks with the new line character. Its put back om the clipboard. 
    await params.quickAddApi.utility.setClipboard(tasks.join("\n"));
};

