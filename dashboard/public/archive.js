(() => {
  const root = $('archive-content');
  const views = {single:'Single-Client', multi:'Multi-Client', wrr:'WRR Data Integrity'};
  const lang = (vi,en) => dateLocale().startsWith('vi') ? vi : en;
  const num = (v,d=0) => Number.isFinite(v) ? v.toLocaleString(dateLocale(),{maximumFractionDigits:d}) : '—';
  const sum = (rows,key) => rows.reduce((n,r) => n+r[key],0);
  const mean = (rows,key) => sum(rows,key)/rows.length;
  const stat = (rows,key,d=2) => {
    if (!rows.every(r => Number.isFinite(r[key]))) return '—';
    const m=mean(rows,key);
    const sd=Math.sqrt(rows.reduce((s,r)=>s+(r[key]-m)**2,0)/(rows.length-1));
    return num(m,d)+' ± '+num(sd,d);
  };
  const label = lb => `<strong style="color:${colors[lb]}">${names[lb]}</strong>`;
  const table = (head,rows) => `<div class="ar-scroll"><table><thead><tr>${head.map(h=>`<th>${h}</th>`).join('')}</tr></thead>
    <tbody>${rows.map(row=>`<tr>${row.map(v=>`<td>${v}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
  const cards = items => `<div class="ar-cards">${items.map(([k,v])=>`<div>${k}<strong>${v}</strong></div>`).join('')}</div>`;
  const panel = (title,html) => `<section><h2>${title}</h2>${html}</section>`;
  const statuses = rows => ['OK','WARN','FAILED'].map(s=>rows.filter(r=>r.status===s).length).join(' / ');
  function chart(groups,key,title,unit) {
    const max=Math.max(...groups.map(g=>mean(g,key)));
    return `<article class="chart"><h3>${title} <span class="muted">(${unit})</span></h3>${groups.map(g=>{
      const lb=g[0].lb, val=mean(g,key);
      return `<div class="bar-row" style="--color:${colors[lb]}"><div class="bar-label">${label(lb)}<strong>${stat(g,key)}</strong></div>
        <div class="bar-track"><div class="bar" style="width:${max ? val/max*100 : 0}%"></div></div></div>`;
    }).join('')}</article>`;
  }

  function benchmark(all, multi, vus) {
    const rows=all.filter(r=>r.vus===vus);
    const groups=ids.map(lb=>rows.filter(r=>r.lb===lb));
    const errors=lang('HTTP lỗi','HTTP errors');
    const clients=multi ? [['Windows','windows_'],['Ubuntu','ubuntu_']] : [['Ubuntu','']];
    const components=multi ? [['Windows','windows'],['Ubuntu','ubuntu'],['k6 Windows','windows_k6'],['k6 Ubuntu','ubuntu_k6']] : [['Ubuntu','client']];
    const totals = cards([['Request',num(sum(rows,'requests'))],['HTTP 200',num(sum(rows,'http200'))],
      [errors,num(sum(rows,'non200'))],['OK / WARN / FAILED',statuses(rows)]]);
    const byLb=groups.map(g=>[label(g[0].lb),num(sum(g,'requests')),num(sum(g,'non200')),
      num(100*sum(g,'non200')/sum(g,'requests'),7)+'%',statuses(g)]);
    const byClient=groups.flatMap(g=>clients.map(([name,p])=>[label(g[0].lb),name,
      ...['rps','avg_ms','p95_ms','p99_ms','p99_9_ms'].map(k=>stat(g,p+k))]));
    const resources=groups.flatMap(g=>{
      const lb=g[0].lb;
      return [...components,['LB',lb+'-lb'],['Backend 1','backend-1'],['Backend 2','backend-2']].map(([name,p])=>
        [label(lb),name,stat(g,p+'_cpu_avg'),stat(g,p+'_ram_avg')]);
    });
    const detail=rows.map(r=>[label(r.lb),r.repeat,esc(r.status),num(r.requests),num(r.non200),num(r.rps,2),num(r.avg_ms,3)]);
    return `<p class="muted">${lang('Windows, Ubuntu VMware và Docker dùng chung một laptop vật lý.','Windows, Ubuntu VMware and Docker share one physical laptop.')}
      ${multi?'Windows + Ubuntu · '+vus/2+' + '+vus/2+' VUs':'Ubuntu · '+vus+' VUs'} · GET /api · 30 s</p>
      ${totals}
      <div class="ar-charts">${chart(groups,'rps','Throughput','RPS')}${chart(groups,'avg_ms',tr('Độ trễ trung bình'),'ms')}</div>
      <p class="muted">${lang('Trung bình ± độ lệch chuẩn mẫu của 3 lượt, gồm WARN và FAILED. Tỷ lệ lỗi tính trên tổng request.','Mean ± sample SD of 3 runs including WARN and FAILED. Error rate uses total requests.')}</p>
      ${table(['LB','Request',errors,tr('Tỷ lệ lỗi'),'OK / WARN / FAILED'],byLb)}
      ${panel(lang('Độ trễ theo client · ms','Latency by client · ms'),table(['LB','Client','RPS','Avg','P95','P99','P99.9'],byClient)+
        `<p class="muted">${lang('Phân vị tính riêng từng client. Dấu — chỉ số liệu không được ghi nhận.','Separate client percentiles. A dash indicates an unavailable metric.')}</p>`)}
      ${panel(lang('Tài nguyên trung bình','Average resources'),table(['LB',lang('Thành phần','Component'),'CPU (%)','RAM (MiB)'],resources)+
        `<p class="muted">${lang('CPU máy tính theo toàn hệ thống. Với k6 và container, 100% là một CPU logic.','Host CPU is system-wide. For k6 and containers, 100% is one logical CPU.')}</p>`)}
      ${panel(lang('Chi tiết từng lượt','Individual runs'),table(['LB','#',lang('Trạng thái','Status'),'Request',errors,'RPS','Avg (ms)'],detail)+
        `<p class="muted">RUN-ID · ${esc(rows[0].run_id)}</p>`)}
      <p>${lang('Toàn bộ 4 mức tải','All four loads')} · ${all.length} ${lang('lượt','runs')} · ${num(sum(all,'requests'))} request · ${num(sum(all,'non200'))} ${errors} · OK / WARN / FAILED · ${statuses(all)}</p>`;
  }
  function integrityCards({comparison,summary},requestLabel='Request') {
    const n=sum(comparison,'redis_count');
    const valid=sum(comparison,'read_valid');
    return cards([[lang('Bản ghi','Records'),num(n)],[requestLabel,num(sum(summary,'requests'))],
      [lang('Toàn vẹn','Integrity'),num(100*valid/n,3)+'%'],[lang('Đọc chéo qua LB','Cross-reads via LB'),num(sum(comparison,'read_cross'))]]);
  }
  function integrity({comparison,summary,controls,run}) {
    const distribution=comparison.map(r=>[label(r.lb),...['write','read'].flatMap(p=>{
      const a=r[p+'_b1'],b=r[p+'_b2'];
      return [a+' / '+b,num(a*100/(a+b),1)+'% / '+num(b*100/(a+b),1)+'%'];
    }),r.read_cross]);
    const checks=comparison.map(r=>{
      const rows=summary.filter(x=>x.lb===r.lb);
      return [label(r.lb),num(r.redis_count),num(r['backend-1_valid']),num(r['backend-2_valid']),
        ...['missing','duplicates','bad_payload','bad_checksum','http_errors'].map(k=>sum(rows,k))];
    });
    const control=['local','shared'].map(store=>{
      const samples=controls.filter(x=>x.store===store);
      return [store==='local'?lang('Bộ nhớ riêng','Local memory'):lang('Redis dùng chung','Shared Redis'),
        ...['backend-1','backend-2'].map(b=>[...new Set(samples.filter(t=>t.phase===b).map(t=>'HTTP '+t.status))].join(', '))];
    });
    return integrityCards({comparison,summary})+
      `<div class="ar-flow"><b>Ubuntu<small>10 workers</small></b>→<b>Load Balancer<small>WRR 3:1</small></b>→
        <div><b>Backend 1 · 75%</b><b>Backend 2 · 25%</b></div>→<b>Redis<small>${lang('Dùng chung','Shared')}</small></b></div>
      <h2>${lang('Phân phối request · kỳ vọng 75% / 25%','Request distribution · target 75% / 25%')}</h2>
      ${table(['LB',lang('Ghi B1 / B2','Write B1 / B2'),'%',lang('Đọc B1 / B2','Read B1 / B2'),'%',lang('Đọc chéo','Cross-reads')],distribution)}
      <p class="muted">${lang('WRR chọn backend cho từng request. Mỗi backend nhận trọn payload. Đọc chéo là khi backend đọc khác backend ghi.','WRR selects a backend per request. Each receives the entire payload. Cross-reads use a different backend from the writer.')}</p>`+
      panel(lang('Đối chiếu ID, payload và SHA-256','ID, payload and SHA-256 verification'),
        table(['LB','Redis',lang('Đúng B1','Valid B1'),lang('Đúng B2','Valid B2'),lang('Thiếu','Missing'),lang('Trùng','Duplicates'),lang('Sai payload','Bad payload'),lang('Sai SHA-256','Bad SHA-256'),lang('HTTP lỗi','HTTP errors')],checks)+
        `<p class="muted">${lang('Mỗi ID có một lần ghi, một lần đọc qua LB và hai lần đọc trực tiếp. Client tự tính lại SHA-256.','Each ID has one write, one read via the LB and two direct reads. The client recalculates SHA-256.')}</p>`)+
      panel(lang('Đối chứng · ghi tại Backend 1','Control · write to Backend 1'),
        table([lang('Lưu trữ','Storage'),lang('Đọc tại B1','Read B1'),lang('Đọc tại B2','Read B2')],control)+
        `<p>${lang('Redis dùng chung cho phép đọc từ cả hai backend. Redis đơn lẻ chưa có HA và không bảo đảm dữ liệu bền vững trong mọi sự cố.','Shared Redis supports reads from both backends. A standalone Redis instance does not provide HA or guaranteed durability across failures.')}</p>
        <p class="muted">RUN-ID · ${esc(run)}</p>`);
  }

  let data, pending;
  async function render() {
    const route=location.hash.split('?')[0];
    const demo=route==='#/demo' && $('demo-algorithm').value==='weighted-round-robin';
    const proof=$('wrr-proof');
    proof.hidden=$('redis-store').hidden=!demo;
    if (!demo && route!=='#/archive') return;
    const target=demo ? $('wrr-metrics') : root;
    if (demo) {
      $('redis-store').querySelector('small').textContent=lang('Kho dùng chung · Sơ đồ kiến trúc','Shared store · Architecture diagram');
      proof.querySelector('h3').textContent=lang('Kiểm chứng toàn vẹn dữ liệu','Data integrity verification');
      proof.querySelector('strong').textContent=lang('Kết quả WRR đã lưu','Saved WRR results');
      proof.querySelector('p').textContent=lang(
        'WRR phân phối số lượng request, không chia nhỏ payload. Redis dùng chung giúp cả hai backend truy xuất cùng một dữ liệu. Demo HTTP trực tiếp chỉ hiển thị luồng đến backend.',
        'WRR distributes requests without splitting payloads. Shared Redis gives both backends access to the same data. The live HTTP demo only shows traffic up to the backends.');
      proof.querySelector('a').textContent=lang('Xem chi tiết kiểm chứng toàn vẹn dữ liệu','View data integrity verification details');
    }
    if (!data) {
      target.textContent=lang('Đang đọc dữ liệu…','Loading…');
      if (pending) return;
      try { pending=api('/api/archive'); data=await pending; }
      catch { (proof.hidden ? root : $('wrr-metrics')).textContent=lang('Không đọc được kết quả đã lưu. Hãy kiểm tra thư mục minh chứng và tải lại trang.','Cannot read saved results. Check the evidence folders and reload.'); return; }
      finally { pending=null; }
      return render();
    }
    if (demo) {
      const errors=['missing','duplicates','bad_payload','bad_checksum'].map(k=>num(sum(data.wrr.summary,k)));
      target.innerHTML=integrityCards(data.wrr,lang('Request ghi/đọc','Write/read requests'))+'<p>'+lang(
        `Thiếu bản ghi: ${errors[0]} · Trùng bản ghi: ${errors[1]} · Sai payload: ${errors[2]} · Sai SHA-256: ${errors[3]}`,
        `Missing records: ${errors[0]} · Duplicates: ${errors[1]} · Payload mismatches: ${errors[2]} · SHA-256 mismatches: ${errors[3]}`)+'</p>';
      return;
    }
    const params=new URLSearchParams(location.hash.split('?')[1]);
    const view=Object.hasOwn(views,params.get('view'))?params.get('view'):'multi';
    const loads=[10,50,100,200];
    const vus=loads.includes(Number(params.get('vus')))?Number(params.get('vus')):100;
    const link=(v,n)=>'#/archive?view='+v+'&amp;vus='+n;
    const active=flag=>flag?'aria-current="page"':'';
    root.innerHTML=`<div class="ar-head"><nav class="demo-tabs">${Object.entries(views).map(([k,title])=>
      `<a href="${link(k,vus)}" ${active(k===view)}>${title}</a>`).join('')}</nav>
      <strong>${lang('Dữ liệu đã lưu','Saved results')} · ${view==='single'?'20':'23'}/12/2026</strong></div>
      ${view==='wrr'?integrity(data.wrr):`<div class="ar-loads">${loads.map(v=>`<a href="${link(view,v)}" ${active(v===vus)}>${v} VUs</a>`).join('')}</div>${benchmark(data[view],view==='multi',vus)}`}`;
  }
  $('demo-algorithm').addEventListener('change',render);
  window.addEventListener('hashchange',render);
  onLanguage(render);
  render();
})();
