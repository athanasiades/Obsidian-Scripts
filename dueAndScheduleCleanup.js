// =============================================================================
// dueAndScheduleCleanup.js
// QuickAdd Macro Script
// -----------------------------------------------------------------------------
// PURPOSE:
//   Audits all open tasks across the "Athanasiades" vault directory and
//   identifies tasks missing a due date (📅) or scheduled date (⏳).
//   Intended to normalize task metadata — particularly to insert missing
//   date fields and add "%%end%%" markers to recurring tasks that lack them.
//
// BEHAVIOR:
//   - Scans all .md files under the "Athanasiades" directory
//   - Matches open and completed task lines (- [ ] and - [x])
//   - For each task, extracts emoji date fields: ➕ created, 🛫 start,
//     ⏳ scheduled, 📅 due, ✅ completed, ❌ cancelled
//   - Flags tasks where hasScheduled or hasDue is missing and adds them
//     to the results array
//   - appendEndToTasksWithoutDue() is a stub that adds "%%end%%" to
//     recurring tasks without the marker — full file-write logic is
//     currently commented out
//   - Currently logs results to console only; no vault files are modified
//
// USAGE:
//   Trigger via a QuickAdd Macro for diagnostic/audit runs.
//   File-write logic is commented out and must be enabled before use
//   as a live cleanup tool.
//
// NOTE: Contains several known issues flagged for fix:
//   - `const updatedTasks =` on line 15 is incomplete (no assignment value);
//     the forEach result is discarded
//   - appendEndToTasksWithoutDue references `isPackrat` (undeclared in scope)
//     instead of `t.isPackrat`
//   - The inner loop `if (stDt[i] = "")` uses assignment instead of comparison
//   - hasStart may be null when accessed as hasStart[1] if no 🛫 is present
//
// INPUTS:  None (operates on vault files under "Athanasiades" directory)
// OUTPUTS: Console log of tasks missing due or scheduled dates (no file writes)
// =============================================================================

module.exports = async (params) => {
// Main execution

// Helper function to format a date
const formatDate = (date) => date.toISOString().split('T')[0];

// Get the current date for missing tags
const currentDate = formatDate(new Date());
// Import file manager
const { app } = params;



const tasks = await getAllTasksFromDirectory(params, "Athanasiades");
const updatedTasks = 

tasks.forEach(task => console.log(`File: ${task.file}\nTask: ${task.task}\nNewTask: ${appendEndToTasksWithoutDue(task)}\n`));
console.log("Number of tasks found: " + tasks.length);
console.log("Tasks updated successfully!");    



}

async function getAllTasksFromDirectory(params, directory) {
    
    const files = app.vault.getFiles(); // Get all files in the vault

    let tasks = []; // To store the tasks


    // Filter files based on the directory path
    const markdownFiles = files.filter(file => 
        file.path.includes(directory) && file.extension === 'md'
    );

    for (const file of markdownFiles) {
        const content = await app.vault.read(file); // Read the file content
        // Match tasks (with or without ⏳ or 📅)
        const taskRegex = /^- \[( |x|X)\] .+/gm;
        const matches = [...content.matchAll(taskRegex)];

        // Process each task
        matches.forEach(match => {
            let hasScheduled = "";
            let hasDue="";
            let hasCreated="";
            let hasCompleted="";
            let hasCanceled="";
            const taskLine = match[0];
            const position = match.index;

            // Check for missing tags
            hasScheduled = taskLine.match(/⏳\s+(\d{4}-\d{2}-\d{2})/) ;
            hasDue = taskLine.match(/📅\s+(\d{4}-\d{2}-\d{2})/) ;
            hasCreated = taskLine.match(/➕\s+(\d{4}-\d{2}-\d{2})/);  
            hasCompleted = taskLine.match(/✅\s+(\d{4}-\d{2}-\d{2})/);   
            hasCanceled = taskLine.match(/❌\s+(\d{4}-\d{2}-\d{2})/);   
            hasStart = taskLine.match(/🛫\s+(\d{4}-\d{2}-\d{2})/);  
            const isPackrat =  /\%\%end\%\%/.test(taskLine);
            const isRecurring = /🔁/.test(taskLine);

            if (!hasScheduled || !hasDue) {
                tasks.push({
                    task: taskLine,             // The task line
                    file: file.path,            // The file path
                    position: position,         // Position in the file
                    isRecurring: isRecurring, 
                    isPackrat: isPackrat,
                    hasCreated: hasCreated[1],
                    hasStart: hasStart[1],
                    hasScheduled: hasScheduled[1], 
                    hasDue: hasDue[1],
                    hasCompleted: hasCompleted[1],
                    hasCanceled: hasCanceled[1],
                    updatedTask: "", 
                });
            }
        });
    }

    return tasks; // Return all tasks
}

// Function to update tasks and append "%%end%%" for tasks without due dates
function appendEndToTasksWithoutDue(t) {
    //for (const t of tasks) {
        let updatedTask = t.task;
        const icn = [`➕`,`🛫`,`⏳`,`📅`,`❌`,`✅`];
        const stDt = [t.hasCreated,t.hasStart,t.hasScheduled,t.hasDue,t.hasCanceled, t.hasCompleted];
        if (t.isRecurring && !isPackrat) {
            // Insert "%%end%%" to recurring tasks which do not have it.
            updatedTask = updatedTask.replace(`🔁`, `%%end%% 🔁`);
        }

        let due_idx = 0;
        let scheduled_idx = 0;
        let created_idx = 0;
        let completed_idx = 0;
        let canceled_idx = 0;
        let nextMeta_idx = updatedTask.length;
        let dt = "";


        for (let i = 0; i < 5; i++) {
            if (stDt[i] = "") {
                for (let j = 0; j < 7; j++) {
                    if (stDt[j] != "") {
                        stDt[i] = stDt[j];
                    }
                }    
            } 
        }



        return updatedTask;
/*
            // Load the file where the task is located
            const file = app.vault.getAbstractFileByPath(t.filePath);
            if (!file) {
                console.error(`File not found: ${t.filePath}`);
                continue;
            }

            // Read the file content
            const fileContent = await app.vault.read(file);

            // Replace the task in the file content
            const updatedContent = fileContent.replace(t.task, updatedTask);

            // Save the updated content back to the file
            await app.vault.modify(file, updatedContent);

            console.log(`Updated task in ${t.filePath}: ${updatedTask}`);
        }
    
        */
    
}
