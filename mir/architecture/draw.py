"""Generate the editable architecture sheet. Run with Python 3 and Inkscape."""
from pathlib import Path
from html import escape
from subprocess import run
from os import chdir
chdir(Path(__file__).parent)
W,H=2200,1650
ink='#ecf1de'; faint='#a9bfc4'; gold='#ffcb74'; mint='#71f4c2'; blue='#83caff'; red='#ff897a'; line='#436069'
a=[f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<title>Rattle Mixie — compiler architecture and proof boundaries</title>
<defs><pattern id="grid" width="25" height="25" patternUnits="userSpaceOnUse"><path d="M25 0H0V25" fill="none" stroke="#1b3741" stroke-width="1"/></pattern></defs>
<rect width="100%" height="100%" fill="#0b1c25"/><rect width="100%" height="100%" fill="url(#grid)"/>''']
def rect(x,y,w,h,c=line,fill='none',sw=1.5):
    a.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="{c}" stroke-width="{sw}"/>')
def text(x,y,t,z=19,c=ink,b=False,mono=True):
    font='DejaVu Sans Mono' if mono else 'DejaVu Sans'
    a.append(f'<text xml:space="preserve" x="{x}" y="{y}" font-family="{font}" font-size="{z}" font-weight="{700 if b else 400}" fill="{c}">{escape(t)}</text>')
def wire(path,c=mint,dash=False):
    a.append(f'<path d="{path}" stroke="{c}" fill="none" stroke-width="3" stroke-dasharray="{"8 7" if dash else "none"}"/>')
def arrow(x,y,c=mint,rot=0):
    a.append(f'<path transform="translate({x} {y}) rotate({rot})" d="M0 0L-14 -7V7Z" fill="{c}"/>')
def header(y,n,s):
    text(63,y,n,21,gold,True);text(122,y,s,22,ink,True)
def box(x,y,w,h,tag,title,lines,c=mint):
    rect(x,y,w,h,line,'#102732')
    wire(f'M{x} {y}h{w}',c)
    text(x+17,y+29,tag,17,c,True)
    text(x+17,y+66,title,25,ink,True,False)
    for i,t in enumerate(lines):text(x+17,y+99+i*26,t,18,faint)
def across(x,y,c=mint):
    wire(f'M{x} {y}h40',c);arrow(x+40,y,c)
rect(28,28,2144,1594,line)
for x in [28,2172]:
    for y in [28,1622]:wire(f'M{x-11} {y}h22M{x} {y-11}v22',ink)
text(62,76,'MIXIE   /   RATTLE     +     SYSTEMS ENGINEERING                                      DRAWING  03    •    FRAME PROOFS',18,gold,True)
text(59,148,'The compiler that reads its own code',58,ink,True,False)
text(64,191,'LANGUAGES   /   TRANSFORMATIONS   /   VERIFICATION LAWS',21,faint)
for i,(c,t) in enumerate([(mint,'M   MIXIE PROOF'),(blue,'R   RATTLE FOUNDATION'),(gold,'H   HOST TOOL / TEST'),(red,'?   OPEN OBLIGATION')]):
    x=1520+i%2*315;y=112+i//2*49
    rect(x,y-16,13,13,c,c);text(x+25,y,t,17,c,True)
wire('M62 217H2138',line)
header(260,'01','SELF-APPLICATION   /   Follow the executable Words image from left to right')
def row(y,items):
    for i,(tag,title,lines,c) in enumerate(items):
        x=60+424*i
        box(x,y,384,177,tag,title,lines.split('|'),c)
        if i<4:across(x+384,y+89,items[i+1][-1])
row(300,[
('H 01    TEXT INPUT','Words source','analyze.word or client|Python parses .word text|16 opcodes, u64 + memory',gold),
('M 02    REIFIED INPUT','Module → word stream','Encode postfix syntax|Decode(encode P) = P|for admitted modules',mint),
('H 03    NATIVE RUN','Analyzer in Words','13 functions read P|Propagate facts, retry loops|Emit candidate stream Q',gold),
('M 04    PER-IMAGE CHECK','Decode and validate','Compile Q to Rattle MIR|Check against the reference|pass on compiled P',mint),
('M 05    ACCEPTED TABLE','Optimized Rattle MIR','Same effects for all inputs|Calls, faults and memory|Install only after checking',mint)])
wire('M1948 477V527H1100V478');arrow(1100,478,mint,-90)
rect(1210,507,623,39,'none','#0b1c25')
text(1226,534,'Rebuild analyzer → run on its own image again',21,mint,True)
text(63,532,'SELF TEST    51 → 50 branches    /    metrics off    2,717 → 2,689 words',19,mint)
wire('M62 565H2138',line)
header(604,'02','COMPILER ROUTES   /   Each row has its own entry point and proof boundary')
def route(y,items):
    for i,(tag,title,l,c) in enumerate(items):
        x=60+530*i
        box(x,y,490,147,tag,title,l.split('|'),c)
        if i<3:across(x+490,y+74,items[i+1][-1])
route(638,[
('M  A1   TREE LANGUAGE','Mixie specializes Mixie','First-order tree specializer|Packed evaluator in mixie.word',mint),
('M  A2   THIRD PROJECTION','Compiler generator','mix(mix, mix) → generator|Packed result at handle 588',mint),
('M  A3   SECOND PROJECTION','Generated compiler','generator(interpreter) → compiler|Tiny tree language at handle 713',mint),
('M  A4   FIRST PROJECTION','Residual tree programs','compiler(DUP) → x ↦ pair(x,x)|compiler(ID)  → x ↦ x',mint)])
route(813,[
('M  B1   WORDS COMPILER','Generated structural compiler','Specialize the MIR interpreter|at a static Words module',mint),
('M  B2   RESIDUAL TABLE','Dispatch-free Rattle MIR','Exact agreement with the MIR pass|Dynamic calls and loops remain',mint),
('H  B3   ROUTINE NATIVE BUILD','Python → C → GCC','Render the checked table as C|Compile and link on Linux',gold),
('H  B4   HOST EXECUTION','x86-64 binary or shared library','Compare results and memory|GCC output has no machine proof',gold)])
route(988,[
('M  C1   CLOSED NATIVE EXAMPLE','Six evaluator functions','Generated MIR + entry + arena|Fixed packed tree input',mint),
('R  C2   VERIFIED BACKEND','RattleMini','Lower MIR to x86-64 and build ELF|Backend theorem relates executions',blue),
('M  C3   ARTIFACT PROOF','Literal Linux ELF','Link source safety and tree result|to the exact modeled image',mint),
('M  C4   OBSERVATION','Normal exit ⇒ code 11','Left child of the computed pair|Under modeled launch assumptions',mint)])
wire('M62 1163H2138',line)
header(1203,'03','PROOF DESK   /   AnTT definitions and proofs → core terms → both Rattle kernels')
for i,(tag,title,lines,c) in enumerate([
('R  /  UPSTREAM','Rattle semantics','MIR syntax, types and effect trees|Byte memory, calls, machine steps|Linux and x86-64 execution models|AnTT elaborator and two kernels|Native nat, char, string extensions',blue),
('M  /  REFERENCE LAW','Abstract interpretation','Known facts hold on each path|Join keeps common facts|Accept H if entry ≤ H and back ≤ H|Exhaustion keeps the original loop|Optimization preserves effect trees',mint),
('M  /  IMPLEMENTATION LAW','128-word frames','Dense facts ⇔ AIState.Valid|clear → reachable, no known facts|clone → exact copy, source intact|merge(X,Y) → join(X,Y)|Returns 0 exactly when Y ≤ X',mint),
('?  /  REMAINING WORK','Complete analyzer proof','Prove output cursor rollback|Prove recursive walk and bounds|Derive agreement for every input|Compile analyzer via RattleMini|Connect its ELF to the optimizer',red)]):
    box(60+530*i,1234,490,226,tag,title,lines.split('|'),c)
text(64,1508,'RELATED CLIENTS',19,gold,True)
text(290,1508,'Scheme list recursion → inferred summaries  /  named recurrence equations → checked DP schedules → Words loops',19,ink)
text(64,1549,'CHECKER STUDY',19,gold,True)
text(290,1549,'Rust evaluator → rustc typed MIR → mode specialization → rebuilt antt-core   •   lockstep proof starts at exported control data',18,ink)
text(64,1593,'SCOPE',18,red,True)
text(290,1593,'The 13-function analyzer still requires per-output validation. The verified ELF above runs the six-function evaluator.',18,faint)
a.append('</svg>')
Path('architecture.svg').write_text('\n'.join(a))
for ext in ('pdf','png'):
    run(['inkscape','architecture.svg','-o','architecture.'+ext],check=True)
