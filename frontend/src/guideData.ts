type Guide = {
  route:string; fees:string; timing:string; scope:string; note:string; docs:string[];
  funding:string; question:string; answer:string; sources:string[][]
}
export const guides:Record<string,Guide>={
  Japan:{
    route:"Temporary visitor",scope:"Delhi · Tourism without a guarantor",
    fees:"₹500 + VFS fee",timing:"Varies by case",
    note:"Use the VFS centre for your consular district. The embassy warns that processing can vary and travel dates do not guarantee priority.",
    docs:["Current passport with more than two blank pages, plus old passports if held","First and last passport page copies on A4","Signed application and a passport photo taken within six months","Flight or cruise schedule and daily itinerary with hotel and contact details"],
    funding:"This checklist covers travel without a guarantor. If someone guarantees your visit, ask VFS for the applicable route before preparing documents.",
    question:"What if I don’t have a tax return?",answer:"The Delhi checklist accepts six months of bank statements when the latest tax return is unavailable. Check whose financial records apply to your profile.",
    sources:[["Embassy of Japan in India","https://www.in.emb-japan.go.jp/itpr_en/Visa.html"],["VFS Delhi checklist · PDF","https://www.vfsglobal.com/one-pager/japan/india/delhi/pdf/Tourism-Visa.pdf"]]
  },
  Singapore:{
    route:"Entry visa",scope:"Mumbai · Social visit",
    fees:"₹2,100 + ₹1,300 agent fee",timing:"3–5 working days",
    note:"Apply before travel. The Mumbai consulate’s estimate excludes submission day, weekends and holidays. Allow extra time for additional checks.",
    docs:["Signed Form 14A","Colour passport photo taken within three months","Passport biodata copy with six months of validity from entry","Check Form V39A requirements with your authorised agent"],
    funding:"A local contact may provide a letter of introduction. Check the consulate’s contact criteria. Paying for a trip and acting as a local contact are separate roles.",
    question:"Does visa validity determine my stay?",answer:"The visit pass issued at entry sets the permitted stay. Check the dates granted on arrival.",
    sources:[["Singapore Consulate in Mumbai","https://mumbai.mfa.gov.sg/consular-services/visa-information/"]]
  },
  Thailand:{
    route:"Tourism exemption",scope:"Tourism only · Up to 30 days",
    fees:"No visa fee if exempt",timing:"No visa processing if exempt",
    note:"The New Delhi embassy lists a 30-day exemption for ordinary Indian passports until further notice. Recheck the rule before travelling.",
    docs:["Ordinary Indian passport","Check your arrival and departure dates against the exemption","Complete the Thailand Digital Arrival Card for each entry"],
    funding:"Confirm any proof of funds or third-party support with Thai authorities. A sponsor does not extend the exemption.",
    question:"Is the arrival card a visa?",answer:"The TDAC records arrival details. Travellers using the exemption still need to complete it. Use the official immigration portal.",
    sources:[["Thai Embassy in New Delhi","https://newdelhi.thaiembassy.org/en/page/visa"],["Arrival card guidance","https://london.thaiembassy.org/en/page/thailand-digital-arrival-card-tdac"],["Official TDAC portal","https://tdac.immigration.go.th/"]]
  },
  UAE:{
    route:"Single-entry tourist visa",scope:"Dubai · Tourism sponsor",
    fees:"AED 200–300 + VAT",timing:"Confirm with sponsor",
    note:"This page covers Dubai’s sponsored tourist route. Check other entry options separately. Ask for a written total including sponsor charges and any additional fees.",
    docs:["Passport copy","Personal photograph","Confirm onward or return travel and insurance evidence with your sponsor"],
    funding:"This route requires a UAE tourism establishment as sponsor. Someone paying your travel expenses does not automatically qualify as the visa sponsor.",
    question:"What is the base fee?",answer:"Dubai lists AED 200 for 30 days or AED 300 for 60 days, plus 5% VAT. Additional charges may apply.",
    sources:[["GDRFA Dubai · Tourist visa","https://gdrfad.gov.ae/en/services/f9e586fe-0642-11ec-0320-0050569629e8"]]
  }
}
export function duration(a:string,b:string){
  return a&&b?1+(Date.parse(b)-Date.parse(a))/86400000:0
}
