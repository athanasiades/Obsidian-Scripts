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
    const ogpathList = ogpath.split("/");
    const prjPos = ogpathList.indexOf("Projects");
    const basepath = ogpathList.slice(0, prjPos+1).join("/");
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
    
    const nxtID = nextId(arrId);

    return nxtID;
}

module.exports = getLargestIdeaNumber;

function nextId(arrId) {
    let diffArrIf = [];
    diffArrIf[0] = 0;
    let firstGap = -1;
    for (var i = 0; i <= arrId.length - 1; i++) {
        if (arrId[i] > i+1) {
            console.log(`The gap is ${arrId[i]} and ${i+1}`);
            return i;
        } else if (arrId[i] < i + 1) {
            console.log(`This ${arrId[i]} is repeated.`);
        }
    }
    console.log(`Result: ${arrId.length}`);
    return arrId.length;
}

