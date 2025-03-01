function ideaType() {
    const projType = ["Knowledge, Skills, Abilities","Time Management Optimization", "Render Assistance", "Wood Working", "Knowledge Base Management", "Fun"];
    const projTypeTag = ["KSA", "TMO", "HLP","WW","KBM","FUN" ];
    return tp.system.suggester(projType, projTypeTag);
};
module.exports = ideaType;