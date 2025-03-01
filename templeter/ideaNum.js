const fs = require('fs');
const path = require('path');

function getLargestIdeaNumber(relativeParentFolderPath) {
    const whereIam = ["C:/Users/athanasn/OneDrive/RECORDS/FAMILY/NICHOLAS/Mental health/Life/Obsidian Life/Athanasiades/Mental Health/Projects/Completed",
                        "C:/Users/athanasn/OneDrive/RECORDS/FAMILY/NICHOLAS/Mental health/Life/Obsidian Life/Athanasiades/Mental Health/Projects/Pending",
                        "C:/Users/athanasn/OneDrive/RECORDS/FAMILY/NICHOLAS/Mental health/Life/Obsidian Life/Athanasiades/Mental Health/Projects/In Progress"];
    let i =0;
    whereIam.forEach(pth =>{
        console.log("Page path is " + pth);
        const filesAndFolders = fs.readdirSync(pth);
        filesAndFolders.forEach(item => {
            i++;
            console.log("Num: "+ i +" => " +item);
        });
    });
        
    
    /*
    const absolutePath = path.resolve(relativeParentFolderPath);
    let largestNumber = 0;

    function traverseDirectory(directory) {
        const filesAndFolders = fs.readdirSync(directory);

        filesAndFolders.forEach(item => {
            const fullPath = path.join(directory, item);
            const stats = fs.statSync(fullPath);

            if (stats.isDirectory()) {
                traverseDirectory(fullPath);
            } else if (stats.isFile() && item.startsWith('Idea - ')) {
                const numberPart = item.replace('Idea - ', '').split('.');
                const number = parseInt(numberPart, 10);
                if (!isNaN(number) && number > largestNumber) {
                    largestNumber = number;
                }
            }
        });
    }

    try {
        traverseDirectory(absolutePath);
    } catch (error) {
        console.error('Error reading folder:', error);
    }

    return largestNumber+1;
    */
   return i;
}

module.exports = getLargestIdeaNumber;
// Example usage:
//const parentFolderPath = './your-parent-folder';
//const largestNumber = getLargestIdeaNumber(parentFolderPath);
//console.log('Largest Idea number:', largestNumber);
