import { solve } from './solver.js';

const samples = {
  london: [
    ['Waterloo depot',51.503,-.114],['British Museum',51.5194,-.127],
    ['Tower Bridge',51.5055,-.0754],['Buckingham Palace',51.5014,-.1419],
    ['St Paul’s',51.5138,-.0983],['King’s Cross',51.5308,-.1238],
    ['Borough Market',51.5055,-.091]
  ],
  paris: [
    ['Louvre depot',48.861,2.336],['Eiffel Tower',48.858,2.2945],
    ['Notre-Dame',48.853,2.35],['Arc de Triomphe',48.874,2.295],
    ['Palais Garnier',48.872,2.332],['Luxembourg Gardens',48.846,2.337]
  ],
  manhattan: [
    ['Bryant Park depot',40.7536,-73.9836],['Columbus Circle',40.768,-73.982],
    ['Grand Central',40.7527,-73.9772],['Hudson Yards',40.754,-74.002],
    ['MoMA',40.7614,-73.9776],['Empire State',40.7484,-73.9857]
  ],
  custom: []
};
const el = id => document.getElementById(id);
const preview = document.documentElement.dataset.preview === 'true';
const km = d => d.toFixed(2) + ' km';
const map = el('map');
let stops = [], result, selected, version = 0, optimized = false;
let zoom = 1, pan = [0,0], drag;
if (preview) {
  el('docs').href = 'https://github.com/Hellfire3675/parcelpath/tree/main/app';
  el('docs').firstChild.textContent = 'GitHub ';
}
el('privacy').textContent = preview ? 'The browser preview computes your route on this device.' :
  'This instance sends stops to its own Python API for calculation. Routes are not saved.';

function svg(parent, tag, attributes, text = '') {
  const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  node.textContent = text;
  parent.append(node);
  return node;
}

function itinerary() {
  return optimized && result ? result.order.slice(0,-1) : [...stops.keys()];
}

function draw() {
  map.replaceChildren();
  el('no-map').hidden = stops.length > 0;
  if (!stops.length) return;
  const w = map.clientWidth, h = map.clientHeight;
  const mid = stops.reduce((sum,s) => sum+s.lat,0)/stops.length;
  const x = stops.map(s => ((s.lon-stops[0].lon+540)%360-180)*Math.cos(mid*Math.PI/180));
  const y = stops.map(s => -s.lat);
  const span = a => Math.max(...a)-Math.min(...a);
  const scale = zoom*Math.min((w-128)/Math.max(span(x),1e-8),(h-155)/Math.max(span(y),1e-8));
  const project = (a,i,size,offset) => (a[i]-Math.min(...a)-span(a)/2)*scale + size/2 + offset;
  const points = stops.map((_,i) => [project(x,i,w,pan[0]), project(y,i,h,pan[1])]);
  const order = itinerary();
  const path = [...order,0].map(i => points[i].join(',')).join(' ');
  for (const [width, color] of [[10,'#112634'],[4,optimized?'#63ebc3':'#ffc571']]) {
    svg(map,'polyline',{points:path,stroke:color,'stroke-width':width,'stroke-linejoin':'round',fill:'none'});
  }
  order.forEach((id,n) => {
    const [a,b] = points[id], [c,d] = points[order[(n+1)%order.length]];
    if (Math.hypot(c-a,d-b)>64) svg(map,'path',{
      transform:'translate('+ (a+c)/2 +' '+ (b+d)/2 +') rotate('+ Math.atan2(d-b,c-a)*180/Math.PI +')',
      d:'M-5 -6 L4 0 L-5 6',fill:'none',stroke:'#fff','stroke-width':2.5
    });
  });
  order.forEach((id,n) => {
    const [a,b] = points[id], color = n ? '#6ff3cb':'#ffbf66';
    const marker = svg(map,'g',{transform:'translate('+a+' '+b+')',class:'pin',tabindex:0,
      role:'button','aria-label':'Edit '+stops[id].name});
    svg(marker,'title',{},stops[id].name);
    svg(marker,'circle',{r:24,class:'outer',fill:color});
    svg(marker,'rect',{x:-16,y:-16,width:32,height:32,rx:n?16:8,fill:color,stroke:'#142936','stroke-width':3});
    svg(marker,'text',{y:5,'font-size':14,'font-weight':750,'text-anchor':'middle',fill:'#142936'},n||'D');
    if (w>480 && !points.some(([u,v],j)=>j!==id && Math.abs(a-u)<112 && v>b && v-b<62)) {
      const label = stops[id].name;
      svg(marker,'text',{y:36,'font-size':12,'text-anchor':'middle',fill:'white',stroke:'#192f3c',
        'stroke-width':4,'paint-order':'stroke'},label.length>16 ? label.slice(0,14)+'…':label);
    }
    marker.onclick = () => edit(id);
    marker.onkeydown = e => {
      if (e.key==='Enter'||e.key===' ') { e.preventDefault(); edit(id); }
    };
  });
}

function render() {
  el('count').textContent = stops.length + ' / 12';
  el('empty-list').hidden = !!stops.length;
  el('stops').replaceChildren();
  itinerary().forEach((id,n) => {
    const li = document.createElement('li'), button = document.createElement('button');
    button.className = 'stop';
    button.innerHTML = '<span class="number"></span><span class="details"><span class="label"></span><span class="coords"></span></span><svg><use href="#i-edit"/></svg>';
    if (n) button.firstChild.textContent = n;
    else {
      button.firstChild.classList.add('depot');
      button.firstChild.innerHTML = '<svg><use href="#i-home"/></svg>';
    }
    const {name,lat,lon} = stops[id];
    button.querySelector('.label').textContent = name;
    button.querySelector('.coords').textContent = lat.toFixed(4)+', '+lon.toFixed(4);
    button.onclick = () => edit(id);
    li.append(button);
    el('stops').append(li);
  });
  el('before').setAttribute('aria-pressed', !optimized);
  el('after').setAttribute('aria-pressed', optimized);
  el('after').disabled = el('export').disabled = !result;
  el('add-stop').disabled = stops.length>=12;
  const loading = el('planner').dataset.state==='loading';
  el('optimize').disabled = stops.length<3 || loading;
  el('run-label').textContent = loading?'Optimizing…':'Optimize route';
  el('original-distance').textContent = result ? km(result.original_km):'—';
  el('route-distance').textContent = result ? km(result.distance_km):'—';
  el('saved-distance').textContent = result ? km(result.original_km-result.distance_km):'—';
  el('route-savings').hidden = !result;
  el('route-savings').textContent = result ? result.savings_pct.toFixed(1)+'%':'';
  el('legs').textContent = stops.length>=3 ? stops.length+' legs · Round trip':'Minimum 3 stops';
  draw();
}

async function optimize() {
  const current = ++version;
  el('notice').hidden = true;
  el('planner').dataset.state = 'loading';
  render();
  try {
    let answer;
    if (preview) answer = solve(stops);
    else {
      const response = await fetch('/api/optimize',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({stops}),signal:AbortSignal.timeout(15000)});
      if (!response.ok) throw new Error('Optimization failed');
      answer = await response.json();
    }
    if (version!==current) return;
    result = answer;
    optimized = true;
    el('mode').className = 'online';
    el('mode').textContent = preview ? 'Browser preview':'API connected';
    el('planner').dataset.state = 'ready';
  } catch {
    if (version!==current) return;
    el('mode').className = 'issue';
    el('mode').textContent = 'Check route';
    el('notice').textContent = 'Unable to calculate. Check your stops and try again.';
    el('notice').hidden = false;
    el('planner').dataset.state = 'error';
  }
  render();
}

function resetView(level=1) {
  zoom = level;
  pan = [0,0];
  map.classList.toggle('enlarged',zoom>1);
  draw();
}
function loadSample(key) {
  stops = samples[key].map(([name,lat,lon])=>({name,lat,lon}));
  changed(key);
}
function changed(key='custom') {
  version++;
  result = null;
  optimized = false;
  el('cities').value = key;
  el('notice').hidden = true;
  el('planner').dataset.state = 'editing';
  resetView();
  if (stops.length>=3) optimize();
  else render();
}

function edit(i) {
  selected = i;
  const stop = stops[i];
  el('edit-title').textContent = stop?'Edit stop':'Add stop';
  el('remove-stop').hidden = !stop;
  for (const field of ['name','lat','lon']) el('stop-'+field).value = stop?.[field] ?? '';
  el('position').replaceChildren();
  for(let j=0;j<stops.length+Number(!stop);j++)
    el('position').add(new Option(j?String(j+1):'1 · Depot',j));
  el('position').value = i;
  el('editor').showModal();
}
el('stop-name').oninput = e => e.target.setCustomValidity(e.target.value.trim()?'':'Enter a name');
el('stop-form').onsubmit = e => {
  e.preventDefault();
  stops.splice(selected,1);
  stops.splice(+el('position').value,0,{name:el('stop-name').value.trim(),
    lat:+el('stop-lat').value,lon:+el('stop-lon').value});
  el('editor').close();
  changed();
};
el('remove-stop').onclick = () => { stops.splice(selected,1); el('editor').close(); changed(); };
el('editor').onclose = () => el('stop-name').setCustomValidity('');
el('add-stop').onclick = () => edit(stops.length);
el('help').onclick = () => el('about').showModal();
document.querySelectorAll('.close').forEach(button => button.onclick = () => button.closest('dialog').close());
el('cities').onchange = e => loadSample(e.target.value);
el('clear').onclick = () => loadSample('custom');
el('before').onclick = () => { optimized=false; render(); };
el('after').onclick = () => { optimized=true; render(); };
el('optimize').onclick = optimize;
el('export').onclick = () => {
  const lines = ['ParcelPath · Optimized route · '+km(result.distance_km)];
  result.order.forEach((id,n) => {
    const {name,lat,lon} = stops[id];
    lines.push((n+1)+'. '+name+' ('+lat+', '+lon+')'+(n?'  +'+km(result.legs_km[n-1]):''));
  });
  const a = document.createElement('a');
  a.download = 'parcelpath.txt';
  a.href = URL.createObjectURL(new Blob([lines.join('\n')],{type:'text/plain'}));
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
el('fit').onclick = () => resetView();
el('zoom-in').onclick = () => resetView(Math.min(5,zoom*1.4));
el('zoom-out').onclick = () => resetView(Math.max(1,zoom/1.4));
map.onpointerdown = e => {
  if (zoom<=1 || e.target.closest('.pin')) return;
  map.setPointerCapture(e.pointerId);
  drag = [e.clientX-pan[0], e.clientY-pan[1]];
};
map.onpointermove = e => {
  if (!drag) return;
  pan = [e.clientX-drag[0],e.clientY-drag[1]];
  draw();
};
map.onlostpointercapture = () => { drag=null; };
new ResizeObserver(draw).observe(map);
loadSample('london');
