const corners = [[-1,-1], [1,-1], [1,1], [-1,1]];
const dot = (a,b) => a.reduce((sum,v,i) => sum + v*b[i], 0);
const basis = ([x,y]) => [1,x,y];

// Clip the normalized base to the positive side of the pressure plane.
function clip(a) {
  return corners.flatMap((p,i) => {
    const q = corners[(i+1)%4];
    const u = dot(a,basis(p)), v = dot(a,basis(q));
    const result = u >= 0 ? [p] : [];
    if ((u > 0 && v < 0) || (u < 0 && v > 0)) {
      const t = u/(u-v);
      result.push(p.map((value,j) => value + t*(q[j]-value)));
    }
    return result;
  });
}

function integrate(a) {
  const contact = clip(a);
  const matrix = Array.from({length:3}, () => [0,0,0]);
  let area = 0;
  for (let i=1; i+1<contact.length; i++) {
    const [p,q,r] = [contact[0],contact[i],contact[i+1]];
    const triangle = Math.abs((q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0]))/2;
    area += triangle;
    // Three-point triangle quadrature integrates all quadratic products exactly.
    for (const [u,v,w] of [[4,1,1],[1,4,1],[1,1,4]]) {
      const b = basis(p.map((value,j) => (u*value+v*q[j]+w*r[j])/6));
      for (let row=0; row<3; row++)
        for (let col=0; col<3; col++)
          matrix[row][col] += triangle/12*b[row]*b[col];
    }
  }
  return {contact, matrix, area, values:matrix.map(row => dot(row,a))};
}

function solve(matrix,rhs) {
  const rows = matrix.map((r,i) => [...r,rhs[i]]);
  for (let i=0; i<3; i++) {
    let pivot = i;
    for (let j=i+1; j<3; j++) if (Math.abs(rows[j][i])>Math.abs(rows[pivot][i])) pivot=j;
    [rows[i],rows[pivot]] = [rows[pivot],rows[i]];
    if (!rows[i][i]) return null;
    rows[i] = rows[i].map(v => v/rows[i][i]);
    for (let j=0; j<3; j++) if (j!==i) {
      const factor = rows[j][i];
      rows[j] = rows[j].map((v,k) => v-factor*rows[i][k]);
    }
  }
  return rows.map(r => r[3]);
}

export function calculate({length,width,weight,loads}) {
  const validDimensions = [length, width, weight].every(Number.isFinite)
    && length > 0 && width > 0 && weight >= 0;
  const validLoads = Array.isArray(loads) && loads.every(load =>
    load && [load.p, load.mx, load.my, load.x, load.y, load.hy, load.hx, load.h].every(Number.isFinite)
    && load.h >= 0
  );
  if (!validDimensions || !validLoads) return {status:'Invalid footing dimensions or loads'};

  const P = loads.reduce((sum,l) => sum+l.p,weight);
  const Mx = loads.reduce((sum,l) => sum+l.mx-l.y*l.p-l.hy*l.h,0);
  const My = loads.reduce((sum,l) => sum+l.my+l.x*l.p+l.hx*l.h,0);
  if (![P,Mx,My].every(Number.isFinite)) return {status:'Load resultants exceed numeric range'};
  const base = {P,Mx,My};
  if (P<=0) return {...base,status:'No net compression'};
  const ex=My/P, ey=-Mx/P;
  const x=2*ex/length, y=2*ey/width;
  const kern=3*(Math.abs(x)+Math.abs(y));
  const result={...base,ex,ey,kern};
  if (Math.abs(x)>=1 || Math.abs(y)>=1) return {...result,status:'Resultant at or beyond base edge'};
  const mean=P/(length*width);
  if (!Number.isFinite(mean) || mean <= 0) return {...result,status:'Pressure exceeds numeric range'};
  const target=[1,x,y];
  let a=[1,3*x,3*y];
  let solution=integrate(a);
  if (kern>1) {
    const residual = s => target.map((v,i) => v-s.values[i]);
    for (let i=0; i<100; i++) {
      const error=residual(solution);
      const norm=Math.hypot(...error);
      if (norm<1e-9) break;
      const step=solve(solution.matrix,error);
      if (!step) break;
      let improved=false;
      for (let scale=1; scale>=2**-20; scale/=2) {
        const trial=a.map((v,j) => v+scale*step[j]);
        const next=integrate(trial);
        if (Math.hypot(...residual(next))<norm) {
          [a,solution]=[trial,next];
          improved=true;
          break;
        }
      }
      if (!improved) break;
    }
    if (!(Math.hypot(...residual(solution))<1e-9))
      return {...result,status:'Pressure solver did not converge'};
  }
  const pressures=corners.map(p => Math.max(0,dot(a,basis(p))*mean));
  if (!pressures.every(Number.isFinite)) return {...result,status:'Pressure exceeds numeric range'};
  return {...result,status:kern<=1?'Full contact':'Partial contact',
    pressures, qmax:Math.max(...pressures), qmin:Math.min(...pressures),
    contact:solution.contact, fraction:solution.area/4};
}
