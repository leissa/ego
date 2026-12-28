/* ---------- Inhalte: hier lassen sich leicht eigene Sätze ergänzen ---------- */
// tag: Bildkarte · ich/du: Aussagen · fIch/fDu: Fragen · wer: Frage nach der Person
const FACTS = [
  { icon:"🍎", tag:"Apfel",  ich:"Ich habe den Apfel.",  du:"Du hast den Apfel.",  fIch:"Habe ich den Apfel?",  fDu:"Hast du den Apfel?",  wer:"Wer hat den Apfel?" },
  { icon:"⚽", tag:"Ball",   ich:"Ich habe den Ball.",   du:"Du hast den Ball.",   fIch:"Habe ich den Ball?",   fDu:"Hast du den Ball?",   wer:"Wer hat den Ball?" },
  { icon:"🔑", tag:"Schlüssel", ich:"Ich habe den Schlüssel.", du:"Du hast den Schlüssel.", fIch:"Habe ich den Schlüssel?", fDu:"Hast du den Schlüssel?", wer:"Wer hat den Schlüssel?" },
  { icon:"😋", tag:"satt",   ich:"Ich bin satt.",        du:"Du bist satt.",       fIch:"Bin ich satt?",        fDu:"Bist du satt?",       wer:"Wer ist satt?" },
  { icon:"😴", tag:"müde",   ich:"Ich bin müde.",        du:"Du bist müde.",       fIch:"Bin ich müde?",        fDu:"Bist du müde?",       wer:"Wer ist müde?" },
  { icon:"🥤", tag:"Durst",  ich:"Ich habe Durst.",      du:"Du hast Durst.",      fIch:"Habe ich Durst?",      fDu:"Hast du Durst?",      wer:"Wer hat Durst?" },
  { icon:"🍽️", tag:"Hunger", ich:"Ich habe Hunger.",     du:"Du hast Hunger.",     fIch:"Habe ich Hunger?",     fDu:"Hast du Hunger?",     wer:"Wer hat Hunger?" },
  { icon:"📖", tag:"liest",  ich:"Ich lese ein Buch.",   du:"Du liest ein Buch.",  fIch:"Lese ich ein Buch?",   fDu:"Liest du ein Buch?",  wer:"Wer liest ein Buch?" },
  { icon:"🖍️", tag:"malt",   ich:"Ich male ein Bild.",   du:"Du malst ein Bild.",  fIch:"Male ich ein Bild?",   fDu:"Malst du ein Bild?",  wer:"Wer malt ein Bild?" },
];
// Fragen direkt an das Kind: [Frage, [Ja: ich, du], [Nein: ich, du]]
const ASK = [
  ["Bist du satt?",      ["Ja, ich bin satt.","Ja, du bist satt."],           ["Nein, ich bin nicht satt.","Nein, du bist nicht satt."]],
  ["Hast du Hunger?",    ["Ja, ich habe Hunger.","Ja, du hast Hunger."],      ["Nein, ich habe keinen Hunger.","Nein, du hast keinen Hunger."]],
  ["Hast du Durst?",     ["Ja, ich habe Durst.","Ja, du hast Durst."],        ["Nein, ich habe keinen Durst.","Nein, du hast keinen Durst."]],
  ["Bist du müde?",      ["Ja, ich bin müde.","Ja, du bist müde."],           ["Nein, ich bin nicht müde.","Nein, du bist nicht müde."]],
  ["Magst du Zahlen?",   ["Ja, ich mag Zahlen.","Ja, du magst Zahlen."],      ["Nein, ich mag keine Zahlen.","Nein, du magst keine Zahlen."]],
  ["Magst du Eis?",      ["Ja, ich mag Eis.","Ja, du magst Eis."],            ["Nein, ich mag kein Eis.","Nein, du magst kein Eis."]],
  ["Kannst du lesen?",   ["Ja, ich kann lesen.","Ja, du kannst lesen."],      ["Nein, ich kann nicht lesen.","Nein, du kannst nicht lesen."]],
  ["Möchtest du spielen?",["Ja, ich möchte spielen.","Ja, du möchtest spielen."],["Nein, ich möchte nicht spielen.","Nein, du möchtest nicht spielen."]],
];
const THINGS = ["den Löffel","das Buch","den Stift","den Becher","die Socke","den Ball","das Kissen","den Schuh"];
// Große Zahlen: feste Auswahl, weil jede Zahl eine eigene Aufnahme braucht.
const BIG = [1000,1234,2024,3796,4711,5050,6789,7007,8192,9374,9999,10000,11111,12345,13720,14340,
  16439,17471,19090,20002,21220,24310,27149,30341,33105,34053,38888,42000,47305,49999];

const sentences = text => text.match(/[^.!?]*(?:\.(?=\d)[^.!?]*)*[.!?]/g).map(s=>s.trim());
const slug = s => s.toLowerCase().replace(/ä/g,"ae").replace(/ö/g,"oe").replace(/ü/g,"ue").replace(/ß/g,"ss")
  .replace(/(\d)\.(?=\d)/g,"$1").replace(/·/g,"mal").replace(/[^a-z0-9]+/g,"-").replace(/^-|-$/g,"");
const jaSatz = s => "Ja, " + s[0].toLowerCase() + s.slice(1);

// Alle Sätze, die vorgelesen werden können.
function allLines() {
  const out = [];
  for (const f of FACTS) out.push(f.ich, f.du, f.fIch, f.fDu, f.wer, jaSatz(f.ich), jaSatz(f.du));
  for (const [q] of ASK) out.push(q);
  const amounts = BIG.map(String);
  for (let a=3;a<=10;a++) for (let b=3;b<=10;b++) amounts.push(`${a} · ${b}`);
  for (const n of amounts) out.push(`Ich habe ${n} Muscheln.`, `Du hast ${n} Muscheln.`);
  return out;
}
if (typeof module !== "undefined") module.exports = { allLines, slug };
