// =============================================================================
// selectExcercise.js
// QuickAdd Macro Script
// -----------------------------------------------------------------------------
// PURPOSE:
//   Prompts the user to log a workout session by selecting an exercise type
//   (weights or cardio) and then choosing the specific exercise from a list.
//   Delegates the actual logging to separate QuickAdd choices.
//
// BEHAVIOR:
//   - Prompts: "Is this weights?" (Yes/No)
//   - If YES: presents a suggester with a predefined list of free weight /
//             dumbbell exercises, then calls the 'log strength' QuickAdd choice
//   - If NO:  presents a suggester with aerobic options (Walk, Dance, Swim),
//             then calls the 'log cardio' QuickAdd choice
//
// USAGE:
//   Trigger via a QuickAdd Macro. Requires two downstream QuickAdd choices
//   named exactly 'log strength' and 'log cardio', each accepting an
//   { exercise } variable.
//
// INPUTS:  None (all via interactive prompts)
// OUTPUTS: Passes { exercise } variable to the appropriate downstream choice
// =============================================================================

module.exports = async (params) => {
    let input = "";
    const freeWeightExercises = [
        "Squats",
        "Lunges",
        "Romanian Deadlifts",
        "Dumbbell Step - Ups",
        "Dumbbell Reverse Lunges",
        "Dumbbell Goblet Squats",
        "Deadlifts",
        "Bent - Over Rows",
        "Dumbbell Pullovers",
        "Dumbbell Bent - Over Rows",
        "Dumbbell Renegade Rows",
        "Bench Press",
        "Dumbbell Flyes",
        "Dumbbell Bench Press",
        "Overhead Press",
        "Shoulder Press",
        "Arnold Press",
        "Dumbbell Lateral Raises",
        "Dumbbell Front Raises",
        "Dumbbell Reverse Flyes",
        "Dumbbell Shoulder Press",
        "Bicep Curls",
        "Tricep Extensions",
        "Dumbbell Hammer Curls",
        "Dumbbell / EZ Bar Skull Crushers",
        "Russian Twists",
        "Dumbbell Farmer's Walk",
        "Shrugs",
        "Calf Raises"
    ];

    const aerobicWorkOut = [
        "Walk",
        "Dance",
        "Swim"
    ];

    const wa = await params.quickAddApi.yesNoPrompt("Is this weights?");
    if (wa) {
        // log strength training 
        input = await params.quickAddApi.suggester(freeWeightExercises, freeWeightExercises);
        await params.quickAddApi.executeChoice('log strength', { exercise: input });
    } else {
        // log cardio workout 
        input = await params.quickAddApi.suggester(aerobicWorkOut, aerobicWorkOut);
        await params.quickAddApi.executeChoice('log cardio', { exercise: input });
    }
}
