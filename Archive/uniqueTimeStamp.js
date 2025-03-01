module.exports = async (params) => {
    // Object destructuring. We pull inputPrompt out of the QuickAdd API in params.
    const dt = Date.now();
    return dt.toString(); 
};