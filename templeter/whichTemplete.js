
function whichTemplete() {
    const wd = moment().day();
/* Uncommenting this section the daily note will add monthly and yearly templates which were moved to Athanasiades/Mental Health/Templates/Archive
    const m = moment().month();
    const d = moment().date();
    
  if ((wd == 0 || wd == 6) && m == 12 && d >= 15) {
        return "[[wealth yearly]]";
    }
    if ((wd == 0 || wd == 6) && d >= 23) {
        return "[[wealth monthly]]";
    }
*/
    if (wd == 0 || wd == 6) {
        return "[[Weekend]]";
    } else {
        return "[[Weekday]]";
    }
    
}
module.exports = whichTemplete;