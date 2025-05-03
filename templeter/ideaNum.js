const fs = require('fs');
const path = require('path');
const os = require('os');


function getLargestIdeaNumber(ogpath) {

    let  whereIam = [];
    let filesAndFolders;
    let theGap;


    let arrId = [];

    console.log("original path:" + ogpath);
    /*
    const pcName = os.hostname(); 
    if (pcName == "Chaos" ) {
        whereIam = ["F:/Life/Athanasiades/Mental Health/Projects/Completed",
                    "F:/Life/Athanasiades/Mental Health/Projects/Pending",
                    "F:/Life/Athanasiades/Mental Health/Projects/In Progress"];

    } else {
         whereIam = ["C:/Users/athanasn/OneDrive/RECORDS/FAMILY/NICHOLAS/Mental health/Life/Obsidian Life/Athanasiades/Mental Health/Projects/Completed",
                     "C:/Users/athanasn/OneDrive/RECORDS/FAMILY/NICHOLAS/Mental health/Life/Obsidian Life/Athanasiades/Mental Health/Projects/Pending",
                     "C:/Users/athanasn/OneDrive/RECORDS/FAMILY/NICHOLAS/Mental health/Life/Obsidian Life/Athanasiades/Mental Health/Projects/In Progress"];
    } 
    */
    const basepath = ogpath.slice(0,ogpath.lastIndexOf("/"));
    whereIam = [basepath+"/Completed",
        basepath+"/Pending",
        basepath+"/In Progress"];

    whereIam.forEach(pth =>{
        console.log("Page path is " + pth);
        filesAndFolders = fs.readdirSync(pth);
        filesAndFolders.forEach(item => {
            arrId[arrId.length] = item.split("-")[1];
        });
    });
    arrId.sort(function (a, b) { return a - b });
    console.log("Page ids: " + arrId);
    theGap = gapId(arrId);
    console.log("The gap: " + theGap);
    if (theGap != -1) {
        console.log("Result: " + arrId[theGap - 1]);
        return arrId[theGap-1];
    }
    const res = Number(arrId[arrId.length - 2])+1;
    console.log("Result: " + res);
    return res;
}

module.exports = getLargestIdeaNumber;

function gapId(arrId) {
    let diffArrIf = [];
    diffArrIf[0] = 0;
    let firstGap = -1;
    for (var i = 1; i <= arrId.length - 1; i++)  diffArrIf[i]  =arrId[i] - arrId[i - 1];
    firstGap = diffArrIf.findIndex((value, index, array) => {
        return value > 1;
    });
    return firstGap;
}

