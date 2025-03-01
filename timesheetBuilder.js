module.exports = async (params) =>  {

    const { quickAddApi: { inputPrompt }, app, } = params;
        const targetDirectory = await inputPrompt("Enter the directory you want scanned:");
        const timesheetFilePath = `${targetDirectory}/TIMESHEETS.md`; // Target file for output

        // Get all files in the target directory
        const files = app.vault.getFiles().filter(file => file.path.startsWith(targetDirectory));

        let aggregatedDurations = {};
        let i = 0;
        for (const file of files) {
            //try {
                if (file.path === timesheetFilePath) continue; // Skip TIMESHEETS.md to avoid self-processing

                const content = await app.vault.read(file);
                const pageTitle = file.basename; // Extracting the page title from the filename
                console.log(++i+" - "+pageTitle);
                // Extract JSON structure using a regex
                //const jsonMatch = content.match(/\{[\s\S]*?"entries":\s*\[.*?\][\s\S]*?\}/);
                const jsonMatch = content.split("```simple-time-tracker")[1].split["```"][0]; 

                console.log(jsonMatch);

                if (jsonMatch) {
                    const jsonData = JSON.parse(jsonMatch);

                    if (jsonData.entries && Array.isArray(jsonData.entries)) {
                        jsonData.entries.forEach(entry => {
                            if (entry.startTime && entry.endTime) {
                                addToAggregation(aggregatedDurations, pageTitle, entry.startTime, entry.endTime);
                            }

                            // Include subEntries if available
                            if (entry.subEntries && Array.isArray(entry.subEntries)) {
                                entry.subEntries.forEach(subEntry => {
                                    if (subEntry.startTime && subEntry.endTime) {
                                        addToAggregation(aggregatedDurations, pageTitle, subEntry.startTime, subEntry.endTime);
                                    }
                                });
                            }
                        });
                    }
                }
            //} catch (error) {

            //    console.error(`Error processing file ${file.path}:`, error);
            //}
        }

        // Convert aggregated object to structured data
        let structuredData = Object.keys(aggregatedDurations).map(key => {
            const [page, date] = key.split("|");
            return {
                page,
                date,
                duration: aggregatedDurations[key]
            };
        });

        // Generate Markdown tables by week
        let markdownTables = generateMarkdownTables(structuredData);

        // Write the Markdown output to the TIMESHEETS.md file
        await app.vault.adapter.write(timesheetFilePath, markdownTables);

        console.log(`TIMESHEETS.md updated at: ${timesheetFilePath}`);
    }

    // Function to format date as "YYYY-MM-DD"
    function formatDate(timestamp) {
        return new Date(timestamp).toISOString().split("T")[0];
    }

    // Function to calculate duration in hours as a decimal
    function calculateDuration(startTime, endTime) {
        const start = new Date(startTime);
        const end = new Date(endTime);
        return (end - start) / (1000 * 60 * 60); // Convert to hours
    }

    // Function to aggregate durations
    function addToAggregation(aggregatedDurations, pageTitle, startTime, endTime) {
        const date = formatDate(startTime);
        const key = `${pageTitle}|${date}`;

        const duration = calculateDuration(startTime, endTime);

        if (!aggregatedDurations[key]) {
            aggregatedDurations[key] = 0;
        }

        aggregatedDurations[key] += duration;
        console.log(">>>> " + " start: " + startTime + " end: " + endTime + " Key: " + key + " Duration: " + duration + " total time = " + aggregatedDurations[key]);
    }

    // Function to group data by week and generate Markdown tables
    function generateMarkdownTables(data) {
        let groupedByWeek = {};

        data.forEach(entry => {
            let date = new Date(entry.date);
            let weekStart = getWeekStart(date); // Get the Monday of the week

            let weekKey = weekStart.toISOString().split("T")[0]; // Use Monday as week identifier
            if (!groupedByWeek[weekKey]) {
                groupedByWeek[weekKey] = {};
            }

            if (!groupedByWeek[weekKey][entry.page]) {
                groupedByWeek[weekKey][entry.page] = {};
            }

            let dayOfWeek = date.toLocaleDateString("en-US", { weekday: "long" });

            groupedByWeek[weekKey][entry.page][dayOfWeek] = entry.duration.toFixed(2);
        });

        let markdown = `# Timesheets\n\n`;

        Object.keys(groupedByWeek).forEach(weekStart => {
            markdown += `## Week Starting ${weekStart}\n\n`;

            let pages = Object.keys(groupedByWeek[weekStart]);
            let daysOfWeek = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

            // Generate corresponding dates for the week
            let weekDates = daysOfWeek.map((_, i) => {
                let date = new Date(weekStart);
                date.setDate(date.getDate() + i);
                return date.toISOString().split("T")[0];
            });

            // Header row with days and corresponding dates
            markdown += `| Page | ${daysOfWeek.join(" | ")} |\n`;
            markdown += `|------|${weekDates.map(() => "---").join("|")}|\n`;
            markdown += `|      | ${weekDates.join(" | ")} |\n`;

            pages.forEach(page => {
                let row = `| ${page} `;
                daysOfWeek.forEach(day => {
                    row += `| ${groupedByWeek[weekStart][page][day] || " "} `;
                });
                row += "|\n";
                markdown += row;
            });

            markdown += `\n`;
        });

        return markdown;
    }

    // Function to get the Monday of the given date's week
    function getWeekStart(date) {
        let day = date.getDay(); // 0 = Sunday, 1 = Monday, etc.
        let diff = day === 0 ? -6 : 1 - day; // Adjust when the week starts on Sunday
        return new Date(date.setDate(date.getDate() + diff));
    }




