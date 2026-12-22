(() => {
  const button = document.createElement('button');
  button.textContent = 'Timeline Export';
  button.style.cssText = 'background:#25445e;color:#fff;border:1px solid #577a95;border-radius:5px;padding:8px 12px;cursor:pointer;white-space:nowrap';
  const header = document.querySelector('header');
  if (!header) return;
  header.appendChild(button);
  const dialog = document.createElement('dialog');
  dialog.style.cssText = 'background:#101e2c;color:#dbe8f3;border:1px solid #577a95;border-radius:9px;max-width:min(540px,92vw);width:100%;padding:20px;max-height:90vh;overflow:auto';
  dialog.innerHTML = `
    <style>
      #gps-timeline-form{display:grid;gap:12px;font-size:13px}
      #gps-timeline-form label{display:grid;gap:4px}
      #gps-timeline-form input,#gps-timeline-form select,#gps-timeline-form button{background:#142538;color:#dbe8f3;border:1px solid #577a95;border-radius:5px;padding:8px;min-width:0}
      #gps-timeline-form button{cursor:pointer}
      #gps-timeline-form button:disabled{opacity:.5;cursor:default}
      #gps-timeline-form .fields{display:grid;grid-template-columns:1fr 1fr;gap:8px}
      #gps-timeline-status{white-space:pre-wrap;overflow-wrap:anywhere;margin:0}
    </style>
    <form id="gps-timeline-form">
      <div style="display:flex;justify-content:space-between;align-items:center"><h2 style="font-size:18px;margin:0">GPS Timeline Export</h2><button type="button" id="gps-timeline-close">Close</button></div>
      <label>Field site<select name="site"><option value="GTB">GTB</option><option value="GSPB">GSPB</option><option value="SLB">SLB</option><option value="custom">Custom location</option></select></label>
      <div class="fields"><label>Latitude<input name="lat" type="number" step="any" required></label><label>Longitude<input name="lon" type="number" step="any" required></label></div>
      <div class="fields"><label>Start time<input name="start" type="datetime-local" required></label><label>End time<input name="end" type="datetime-local" required></label></div>
      <label>Time zone offset<select name="offset"><option value="-06:00">UTC−06:00 (CST)</option><option value="-05:00">UTC−05:00 (CDT)</option><option value="+00:00">UTC</option></select></label>
      <div class="fields"><label>Elevation mask (°)<input name="mask" type="number" min="0" max="90" value="15" required></label><label>Skyline radius (m)<input name="radius" type="number" min="50" max="1500" value="500" required></label></div>
      <label>Historical TLE cache date (optional)<input name="tle" type="date"></label>
      <label style="display:flex;align-items:center"><input name="stale" type="checkbox"> Allow stale TLEs (exploratory results only)</label>
      <small>One satellite-position sample per minute, inclusive. Up to 180 minutes. Historical cache must be supplied if the default TLEs are too old.</small>
      <button type="submit" id="gps-timeline-run">Calculate timeline</button>
      <p id="gps-timeline-status" role="status"></p>
      <div class="fields"><button type="button" id="gps-timeline-summary" disabled>Download counts CSV</button><button type="button" id="gps-timeline-details" disabled>Download satellites CSV</button></div>
    </form>`;
  document.body.appendChild(dialog);
  const form = dialog.querySelector('form');
  const fields = form.elements;
  const status = dialog.querySelector('#gps-timeline-status');
  const run = dialog.querySelector('#gps-timeline-run');
  const summary = dialog.querySelector('#gps-timeline-summary');
  const details = dialog.querySelector('#gps-timeline-details');
  let result = null;
  const sites = {
    GTB:[41.5852484,-87.4746080,'2026-12-21T07:32','2026-12-21T07:45'],
    GSPB:[41.5851348,-87.4736297,'2026-12-21T07:48','2026-12-21T07:59'],
    SLB:[41.58455103,-87.47459250,'2026-11-17T15:05','2026-11-17T15:21']
  };
  function clearResult() { result = null; summary.disabled = details.disabled = true; }
  function preset() {
    const s = sites[fields.site.value];
    if (!s) return;
    [fields.lat.value,fields.lon.value,fields.start.value,fields.end.value] = s;
    fields.offset.value = '-06:00';
    fields.tle.value = '';
    clearResult();
  }
  preset();
  fields.site.addEventListener('change',preset);
  form.addEventListener('input',clearResult);
  button.addEventListener('click',() => dialog.showModal());
  dialog.querySelector('#gps-timeline-close').addEventListener('click',() => dialog.close());
  function iso(value) { return value + ':00' + fields.offset.value; }
  function download(rows,filename) {
    if (!rows?.length) return;
    const keys = Object.keys(rows[0]);
    const quote = v => '"' + String(v ?? '').replaceAll('"','""') + '"';
    const csv = [keys.map(quote).join(','), ...rows.map(row=>keys.map(k=>quote(row[k])).join(','))].join('\r\n');
    const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));
    const a=document.createElement('a'); a.href=url; a.download=filename; a.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  form.addEventListener('submit',async e=>{
    e.preventDefault(); clearResult(); run.disabled=true;
    status.textContent='Calculating timeline…';
    const q=new URLSearchParams({lat:fields.lat.value,lon:fields.lon.value,start:iso(fields.start.value),end:iso(fields.end.value),radius_m:fields.radius.value,elevation_mask_deg:fields.mask.value,allow_stale:String(fields.stale.checked)});
    if(fields.tle.value)q.set('tle_date',fields.tle.value);
    for(const el of form.querySelectorAll('input,select'))el.disabled=true;
    try{
      const response=await fetch('/api/pnw/timeline?'+q);
      const data=await response.json();
      if(!response.ok)throw Error(typeof data.detail==='string'?data.detail:JSON.stringify(data.detail));
      result=data;
      summary.disabled=details.disabled=false;
      const warning=data.metadata.stale_tle?' WARNING: stale TLEs; exploratory only.':'';
      status.textContent=data.summary.length+' minute samples, '+data.satellites.length+' satellite records. Maximum TLE age: '+data.metadata.maximum_tle_age_days+' days.'+warning;
    }catch(err){status.textContent=err.message}
    finally{run.disabled=false;for(const el of form.querySelectorAll('input,select'))el.disabled=false;}
  });
  summary.addEventListener('click',()=>download(result?.summary,'gps_timeline_counts.csv'));
  details.addEventListener('click',()=>download(result?.satellites,'gps_timeline_satellites.csv'));
})();
