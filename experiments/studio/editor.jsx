import React, {useState} from "react";
import {createRoot} from "react-dom/client";

const fields = {
  title:"Lesson title", goal:"Learning objective", question:"Question",
  answer:"Correct answer", alternative:"Another answer", feedback:"Explanation"
};
const example = {
  title:"How much should we trust a sensor?",
  goal:"Explain how the Kalman gain changes a position estimate.",
  question:"What is the corrected position when the gain is 0.25?",
  answer:"11 m", alternative:"12 m", feedback:"One quarter of the difference is one metre."
};
function Editor() {
  const [form,setForm]=useState(example);
  const [rows,setRows]=useState([
    {text:"A robot predicts a position of 10 m. Its GPS reads 14 m.", pause:0.5},
    {text:"To correct the prediction, multiply the difference by the gain and add it to 10 m.", pause:0.5}
  ]);
  const [history,setHistory]=useState([]);
  const [status,setStatus]=useState("");
  const [busy,setBusy]=useState(false);
  function change(next) {
    setHistory([...history.slice(-9),rows]);
    setRows(next);
  }
  function update(i,patch) {
    setRows(rows.map((r,j)=>i===j?{...r,...patch}:r));
  }
  async function publish(){
    setBusy(true);
    try {
      const result=await fetch("/practice",{method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({...form,cues:rows})});
      if(!result.ok) throw new Error((await result.json()).detail);
      const url=URL.createObjectURL(await result.blob());
      const a=document.createElement("a");
      a.href=url;
      a.download="practice.zip";
      a.click();
      setTimeout(()=>URL.revokeObjectURL(url),2000);
      setStatus("Practice site prepared.");
    } catch(e){setStatus(e.message);}
    finally{setBusy(false);}
  }
  return <><header><h1>Lesson rehearsal</h1>
    <p>Prepare a text-only practice site. Your edits last until this tab closes or reloads.</p></header>
    <main><section><h2>Narration</h2>
      {rows.map((r,i)=><div key={i}>
        <label>Scene {i+1}<textarea rows="3" maxLength="300" value={r.text}
          onChange={e=>update(i,{text:e.target.value})}/></label>
        <label>Minimum hold in seconds<input type="number" step=".1" min=".3" max="12"
          value={r.pause} onChange={e=>update(i,{pause:Number(e.target.value)})}/></label>
        {i>0&&<button onClick={()=>{const next=rows.slice();next.splice(i-1,2,rows[i],rows[i-1]);change(next);}}>Move up</button>}
        <button disabled={rows.length===1} onClick={()=>change(rows.filter((_,j)=>i!==j))}>Remove</button>
      </div>)}
      <button disabled={rows.length>=12} onClick={()=>change([...rows,{text:"",pause:0.5}])}>Add scene</button>
      <button disabled={!history.length} onClick={()=>{setRows(history.at(-1));setHistory(history.slice(0,-1));}}>Undo</button>
    </section>
    <section><h2>Student practice</h2>
      {Object.entries(fields).map(([key,label])=><label key={key}>{label}
        <input value={form[key]} onChange={e=>setForm({...form,[key]:e.target.value})}/></label>)}
      <button className="primary" disabled={busy} onClick={publish}>Download practice site</button>
      <p role="status">{status}</p>
    </section></main></>;
}
createRoot(document.getElementById("root")).render(<Editor/>);
