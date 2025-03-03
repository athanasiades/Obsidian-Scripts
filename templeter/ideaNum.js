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
    let arrId = [];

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
            arrId[arrId.length] = item.split("-")[1];
        });
    });
    arrId.sort(function (a, b) { return a - b });
    const theGap = gapId(arrId);
    if (theGap) {
        return arrId[theGap-1];
    }

    return arrId[arrId.length-1]+1;
}

module.exports = getLargestIdeaNumber;

function gapId(arrId) {
    let diffArrIf = [];
    diffArrIf[0] = 0;
    let firstGap = 0;
    for (var i = 1; i <= arrId.length - 1; i++)
        diffArrIf[i]  =arrId[i] - arrId[i - 1];
    firstGap = diffArrIf.findIndex((value, index, array) => {
        return value > 1;
    });
    return firstGap;
}

