const fs = require('fs');
const path = require('path');
const os = require('os');


function getLargestIdeaNumber(relativeParentFolderPath) {
    const pcName = os.hostname();
    let  whereIam = [];
    let currentNum = 0;
    let previousNum = 0;
    let diff = 0;  
    let res = 0;
    console.log("Computer Name:" + pcname);
    if (pcName = "Chaos" ) {
        whereIam = ["F:/Obsidian Life/Athanasiades/Mental Health/Projects/Completed",
                    "F:/Obsidian Life/Athanasiades/Mental Health/Projects/Pending",
                    "F:/Obsidian Life/Athanasiades/Mental Health/Projects/In Progress"];

    } else {
         whereIam = ["C:/Users/athanasn/OneDrive/RECORDS/FAMILY/NICHOLAS/Mental health/Life/Obsidian Life/Athanasiades/Mental Health/Projects/Completed",
                     "C:/Users/athanasn/OneDrive/RECORDS/FAMILY/NICHOLAS/Mental health/Life/Obsidian Life/Athanasiades/Mental Health/Projects/Pending",
                     "C:/Users/athanasn/OneDrive/RECORDS/FAMILY/NICHOLAS/Mental health/Life/Obsidian Life/Athanasiades/Mental Health/Projects/In Progress"];
    }

    whereIam.forEach(pth =>{
        console.log("Page path is " + pth);
        const filesAndFolders = fs.readdirSync(pth);
        filesAndFolders.forEach(item => {
            currentNum = item.split("-")[1];
            console.log("Num: " + currentNum + " => " + item);
            diff = currentNum - previousNum;
            if (diff > 1) {
                return (currentNum - 1); 
            }
            previousNum = currentNum;
        });
    });
    
    return current+1;
}

module.exports = getLargestIdeaNumber;