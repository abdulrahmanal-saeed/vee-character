#!/usr/bin/env python3
"""Add expressive physical motion to Dot's existing Vee rig; no redesign.
Usage: python tools/extra_motion.py (Python Pillow + Node sharp).
The neutral Glass 2.0 SVG is imported from render.py verbatim.
"""
from pathlib import Path
import math, re, json, subprocess, tempfile
from PIL import Image
from render import svg
ROOT=Path(__file__).resolve().parents[1]
NEW={
 'HelloWave':('التحية','تميل يمينًا ويسارًا وتلوّح بحلقة ضوئية؛ تحية واحدة عند بدء الجلسة.'),
 'YesNod':('الإيماء بالموافقة','هزتان رأسيّتان خفيفتان مع ابتسامة؛ إقرار مفهوم لا يعني تنفيذ أمر.'),
 'NoShake':('هزّ الرأس بالرفض','هزتان أفقيّتان مع ميل طفيف وفم محايد؛ عند رفض أو تعذّر الطلب.'),
 'Giggle':('الضحكة','تضيق العينان ويتسع الفم مع ارتدادات صغيرة؛ رد مرح من غير مبالغة.'),
 'HeartThanks':('الامتنان','ميل ودود ونبضة قلب ووجنتان لطيفتان؛ شكر بعد تفاعل إيجابي.'),
 'CuriousGaze':('النظر حولها','نظرات يمينًا ويسارًا وحركة رأس دقيقة؛ انتظار أو استكشاف بصري بدون ادعاء تتبع المستخدم.'),
 'CalmBreath':('تنفّس هادئ','طفو وتنفس خفيفان وإغماضة قصيرة؛ حركة Idle اختيارية منخفضة الإزعاج.')
}

def replace_group(s, group, fragment):
    # Count nested groups to remove only the named layer.
    start=s.index(f'<g id="{group}"')
    tokens=list(re.finditer(r'<g(?:\s|>)|</g>',s[start:]))
    depth=0
    for t in tokens:
        if t.group(0).startswith('</'): depth-=1
        else: depth+=1
        if depth==0:
            return s[:start]+fragment+s[start+t.end():]
    raise ValueError(group)

def motion(state,f):
    u=f/30
    p=2*math.pi*u
    fade=math.sin(math.pi*u)**2
    s=svg()
    tx=ty=angle=0; sx=sy=1
    eyes=mouth=status=''
    subtle=.4*math.sin(p)+.2*math.sin(3*p+.53)
    if state=='HelloWave':
        angle=8*math.sin(2*p)*fade; ty=-4*fade+subtle
        # Small warm arcs sweep over the ear, like a wave from the orbital ring.
        a=20+10*math.sin(2*p)
        status=f'<g id="extra"><g transform="translate(421 118) rotate({a:.2f})" opacity="{fade:.3f}" fill="none" stroke="#a995ee" stroke-width="2.8" stroke-linecap="round"><path d="M10 -14 Q23 -7 20 5"/><path d="M19 -25 Q38 -14 33 7"/><circle cx="1" cy="-19" r="2.5" fill="#c5afea" stroke="none"/></g></g>'
    elif state=='YesNod':
        # Two sequential soft nods: rotate in the sagittal plane using y-scale.
        n=(.5-.5*math.cos(4*p))*fade; ty=7*n+subtle; sy=1-.065*n
        angle=1.6*math.sin(2*p)*fade
    elif state=='NoShake':
        tx=8*math.sin(3*p)*fade; angle=-7*math.sin(3*p)*fade; ty=subtle
        m=fade
        mouth=f'<g id="mouth"><path d="M308 196 Q320 {207-13*m:.2f} 332 196" fill="none" stroke="#E6E4FF" stroke-width="4.8" stroke-linecap="round"/></g>'
    elif state=='Giggle':
        b=(.5-.5*math.cos(6*p))*fade; ty=-8*b+subtle; sy=1+.023*b; angle=3*math.sin(3*p)*fade
        e=fade
        eyes=f'<g id="eyes" stroke="#E6E4FF" stroke-width="5" fill="none" stroke-linecap="round"><path d="M275 {171+3*(1-e):.2f} Q287 {151+15*(1-e):.2f} 299 {171+3*(1-e):.2f} M341 {171+3*(1-e):.2f} Q353 {151+15*(1-e):.2f} 365 {171+3*(1-e):.2f}" filter="url(#glow)" opacity=".7" stroke-width="8"/><path d="M275 {171+3*(1-e):.2f} Q287 {151+15*(1-e):.2f} 299 {171+3*(1-e):.2f} M341 {171+3*(1-e):.2f} Q353 {151+15*(1-e):.2f} 365 {171+3*(1-e):.2f}"/></g>'
        mouth=f'<g id="mouth"><path d="M305 194 Q320 {197+5*b:.2f} 335 194 Q332 {207+11*fade:.2f} 320 {209+8*fade:.2f} Q308 {207+11*fade:.2f} 305 194Z" fill="#E6E4FF"/><path d="M313 {205+4*b:.2f} Q320 {201+5*b:.2f} 327 {205+4*b:.2f}" stroke="#b69bdc" fill="none" stroke-width="2"/></g>'
    elif state=='HeartThanks':
        ty=-3*fade+subtle;angle=-5*fade; pulse=1+.13*math.sin(3*p)
        status=f'''<g id="extra" opacity="{fade:.3f}"><ellipse cx="267" cy="191" rx="9" ry="4" fill="#e4a4c9" opacity=".62" filter="url(#glow)"/><ellipse cx="373" cy="191" rx="9" ry="4" fill="#e4a4c9" opacity=".62" filter="url(#glow)"/><g transform="translate(410 {112-10*fade:.2f}) scale({pulse:.3f})"><path d="M0 15 C-5 9 -24 -2 -18 -12 C-14 -20 -4 -18 0 -9 C4 -18 14 -20 18 -12 C24 -2 5 9 0 15Z" fill="#e7b1da" stroke="#a95f99" stroke-width="1.5"/><path d="M-12 -9 Q-10 -14 -5 -10" fill="none" stroke="#fff5ff" stroke-width="2" stroke-linecap="round"/></g></g>'''
    elif state=='CuriousGaze':
        gaze=11*math.sin(p)*fade; angle=4*math.sin(p)*fade;ty=subtle
        # Preserve expression shapes and simply shift them on the visor.
        s=s.replace('<g id="eyes">',f'<g id="eyes" transform="translate({gaze:.2f} 0)">',1)
    elif state=='CalmBreath':
        ty=-5*math.sin(p)+subtle; sx=1+.016*math.sin(p);sy=1+.016*math.sin(p)
        # Blink in a single brief beat, with no sleepy face redesign.
        blink=max(0,1-abs(u-.6)/.105)
        if blink>0:s=s.replace('<g id="eyes">',f'<g id="eyes" transform="translate(0 {170*blink*.85:.2f}) scale(1 {1-blink*.85:.3f})">',1)
    if eyes:s=replace_group(s,'eyes',eyes)
    if mouth:s=replace_group(s,'mouth',mouth)
    s=s.replace('<g id="vee-rig">',f'<g id="vee-rig" transform="translate({tx:.2f} {ty:.2f}) translate(320 180) rotate({angle:.2f}) scale({sx:.4f} {sy:.4f}) translate(-320 -180)">',1)
    # status elements move with Vee; no intermediate frame switches scene.
    if status:s=s.replace('</g></svg>',status+'</g></svg>')
    return s

def main():
    with tempfile.TemporaryDirectory() as d:
        src=Path(d)/'svg';out=Path(d)/'png';src.mkdir();out.mkdir()
        for state in NEW:
            for i in range(30):
                (src/f'{state}-{i:02}.svg').write_text(motion(state,i))
        subprocess.run(['node',str(ROOT/'tools/rasterize.cjs'),str(src),str(out)],check=True)
        for state in NEW:
            fs=[Image.open(out/f'{state}-{i:02}.png').convert('RGB') for i in range(30)]
            fs[8].save(ROOT/'assets/posters'/f'{state}.png')
            sheet=Image.new('RGB',(640,360*30))
            for i,img in enumerate(fs):sheet.paste(img,(0,i*360))
            pal=sheet.quantize(colors=256,method=Image.Quantize.MEDIANCUT)
            fs=[f.quantize(palette=pal,dither=Image.Dither.NONE) for f in fs]
            fs[0].save(ROOT/'assets/gestures'/f'{state}.gif',save_all=True,append_images=fs[1:],duration=100,loop=0,disposal=1,optimize=True)
            result=Image.open(ROOT/'assets/gestures'/f'{state}.gif')
            assert result.size==(640,360) and result.n_frames==30 and result.info['loop']==0,(state,result.n_frames)
            for i in range(30):
                result.seek(i);assert result.info['duration']==100
            print(state,'OK')
    mf=ROOT/'concept-manifest.json';m=json.loads(mf.read_text());m['gestures']=[g for g in m['gestures'] if g['id'] not in NEW]
    for id,(title,desc) in NEW.items():
        m['gestures'].append({'id':id,'title_ar':title,'description_ar':desc,'file':f'assets/gestures/{id}.gif','frames':30,'duration_ms':100,'loop':True,'pose':{'cx':320,'cy':180,'diameter':208,'source_height':360},'playback_hint':'loop for preview; trigger once for transient states' if id not in ['CalmBreath','CuriousGaze'] else 'loop only while appropriate'})
    mf.write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':main()
