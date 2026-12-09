import React from 'react';
import {AbsoluteFill, Audio, Img, OffthreadVideo, Sequence, interpolate, staticFile, useCurrentFrame, Easing} from 'remotion';
import {loadFont} from '@remotion/google-fonts/PlayfairDisplay';
import {loadFont as loadCormorant} from '@remotion/google-fonts/CormorantGaramond';
const {fontFamily: PF} = loadFont('normal', {weights: ['700'], subsets: ['latin']});
const {fontFamily: CG} = loadCormorant('italic', {weights: ['500'], subsets: ['latin']});

const FPS = 30, LEAD = 18, TAIL = 20, FLIP = 20;
const VO = [7.80, 5.71, 5.80, 6.55, 6.36, 7.94, 5.62, 4.09, 3.72];
const CLIP: Record<number, number> = {0: 1, 3: 4, 4: 5, 6: 7, 7: 8};
const SCENES = [
  {t: 'BEFORE BREEDS', c: 'Long before there were breeds, there was this dog.', zoom: 'in', fx: 0.5, fy: 0.45},
  {t: 'PAINTED IN STONE', c: 'Rock shelters of central India, drawn by the first painters.', zoom: 'out', fx: 0.45, fy: 0.4},
  {t: 'AN ANCIENT LANDRACE', c: 'No one designed it. Village life shaped it.', zoom: 'in', fx: 0.35, fy: 0.7},
  {t: 'THE DOG AT THE THRESHOLD', c: 'It slept at the door and kept watch all night.', zoom: 'in', fx: 0.5, fy: 0.6},
  {t: 'THE DOG WHO WALKED TO HEAVEN', c: 'Yudhishthira would not enter heaven without him.', zoom: 'out', fx: 0.5, fy: 0.5},
  {t: 'BUILT BY NATURE', c: 'Built for India, by India itself.', zoom: 'in', fx: 0.5, fy: 0.45},
  {t: 'STILL HERE', c: 'On every street, at every chai stall, in every gali.', zoom: 'out', fx: 0.6, fy: 0.6},
  {t: 'THE ORIGINAL DESI DOG', c: "Bring home a piece of India's oldest story.", zoom: 'in', fx: 0.55, fy: 0.6},
];
const len = (i: number) => Math.round((VO[i]) * FPS) + LEAD + TAIL;
const starts: number[] = []; let acc = 0;
for (let i = 0; i < 9; i++) { starts.push(acc); acc += len(i) + (i === 8 ? 50 : 0); }
export const TOTAL = acc;

const Grain: React.FC = () => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{pointerEvents: 'none', mixBlendMode: 'multiply', opacity: 0.35}}>
      <svg width="1080" height="1920"><filter id="n"><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed={f % 6} /><feColorMatrix values="0 0 0 0 0.45 0 0 0 0 0.33 0 0 0 0 0.2 0 0 0 0.5 0" /></filter><rect width="1080" height="1920" filter="url(#n)" /></svg>
    </AbsoluteFill>
  );
};
const Vignette = () => <AbsoluteFill style={{background: 'radial-gradient(ellipse at center, rgba(0,0,0,0) 55%, rgba(60,35,10,0.55) 100%)'}} />;

const Page: React.FC<{i: number; dur: number}> = ({i, dur}) => {
  const f = useCurrentFrame();
  const s = SCENES[i];
  const p = f / (dur + FLIP);
  const clip = CLIP[i];
  const sc = clip ? 1.02 + 0.04 * p : (s.zoom === 'in' ? 1.06 + 0.12 * p : 1.18 - 0.12 * p);
  const flip = interpolate(f, [dur, dur + FLIP], [0, -100], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: Easing.inOut(Easing.cubic)});
  const shade = interpolate(flip, [-100, 0], [0.6, 0]);
  const tIn = interpolate(f, [8, 26], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  const cIn = interpolate(f, [LEAD, LEAD + 15], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  return (
    <AbsoluteFill style={{perspective: 2400}}>
      <AbsoluteFill style={{transformOrigin: 'left center', transform: `rotateY(${flip}deg)`, backfaceVisibility: 'hidden', background: '#e9dcc0', overflow: 'hidden', boxShadow: flip < 0 ? '30px 0 60px rgba(0,0,0,0.5)' : 'none'}}>
        {(() => {
          const jit = clip ? 0 : 1;
          const jx = jit * Math.round(Math.sin(Math.floor(f / 4) * 12.9898) * 1.5), jy = Math.round(Math.cos(Math.floor(f / 4) * 78.233) * 1.5);
          const sweep = interpolate(f, [0, 34], [-30, 130], {extrapolateRight: 'clamp', easing: Easing.out(Easing.quad)});
          const ink = interpolate(f, [22, 50], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
          const base = {position: 'absolute' as const, width: '100%', height: '100%', objectFit: 'cover' as const, transform: `translate(${jx * jit}px, ${jy * jit}px) scale(${sc})`, transformOrigin: `${s.fx * 100}% ${s.fy * 100}%`};
          const mask = `linear-gradient(115deg, #000 ${sweep - 25}%, rgba(0,0,0,0.4) ${sweep - 8}%, transparent ${sweep}%)`;
          return (<>
            <Img src={staticFile(`img/${i + 1}.jpg`)} style={{...base, filter: 'grayscale(1) contrast(2.4) brightness(1.2) sepia(0.5)', mixBlendMode: 'multiply', WebkitMaskImage: mask, maskImage: mask}} />
            {clip ? <OffthreadVideo muted src={staticFile(`clips/c${clip}.mp4`)} playbackRate={Math.min(1, 238 / (dur + FLIP))} style={{...base, opacity: ink, filter: 'sepia(0.25) contrast(1.05)'}} />
              : <Img src={staticFile(`img/${i + 1}.jpg`)} style={{...base, opacity: ink, filter: 'sepia(0.25) contrast(1.05)'}} />}
          </>);
        })()}
        <Vignette />
        <AbsoluteFill style={{background: 'linear-gradient(180deg, rgba(236,222,192,0.92) 0%, rgba(236,222,192,0.75) 13%, rgba(236,222,192,0) 24%)'}} />
        <div style={{position: 'absolute', top: 150, left: 70, right: 70, textAlign: 'center', opacity: tIn, transform: `translateY(${(1 - tIn) * 14}px)`}}>
          <div style={{fontFamily: CG, fontSize: 34, color: '#6b4a24', letterSpacing: 6, marginBottom: 6}}>{['I','II','III','IV','V','VI','VII','VIII'][i]}</div>
          <div style={{fontFamily: PF, fontWeight: 700, fontSize: s.t.length > 22 ? 62 : 74, lineHeight: 1.1, color: '#3b2410', letterSpacing: 3}}>{s.t}</div>
          <div style={{width: 160, height: 2, background: '#6b4a24', margin: '22px auto 0'}} />
        </div>
        <div style={{position: 'absolute', bottom: 340, left: 70, right: 70, textAlign: 'center', opacity: cIn}}>
          <span style={{fontFamily: CG, fontStyle: 'italic', fontSize: 46, lineHeight: 1.3, color: '#2a1808', background: 'rgba(236,222,192,0.82)', padding: '6px 18px', boxDecorationBreak: 'clone', WebkitBoxDecorationBreak: 'clone'}}>{s.c}</span>
        </div>
        <div style={{position: 'absolute', bottom: 100, left: '50%', transform: 'translateX(-50%)', background: 'rgba(239,227,200,0.9)', borderRadius: 40, padding: '14px 34px', boxShadow: '0 2px 10px rgba(60,35,10,0.25)'}}><Img src={staticFile('logo.png')} style={{height: 56, display: 'block'}} /></div>
        <AbsoluteFill style={{background: `rgba(0,0,0,${shade})`}} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

const End: React.FC = () => {
  const f = useCurrentFrame();
  const a = interpolate(f, [5, 30], [0, 1], {extrapolateRight: 'clamp'});
  const b = interpolate(f, [45, 70], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
  return (
    <AbsoluteFill style={{background: 'radial-gradient(ellipse at center, #efe3c8 40%, #cdb58a 100%)', alignItems: 'center', justifyContent: 'center', textAlign: 'center', padding: 90}}>
      <div style={{opacity: a, fontFamily: PF, fontWeight: 700, fontSize: 84, lineHeight: 1.2, color: '#3b2410'}}>Love them.<br />Treat them well.</div>
      <div style={{opacity: a, fontFamily: CG, fontStyle: 'italic', fontSize: 70, color: '#5a3a18', marginTop: 40}}>They're angels on Earth.</div>
      <div style={{opacity: b, width: 160, height: 2, background: '#6b4a24', margin: '60px auto 30px'}} />
      <Img src={staticFile('logo.png')} style={{opacity: b, height: 130, marginBottom: 30}} />
      <div style={{opacity: b, fontFamily: PF, fontSize: 48, color: '#3b2410', letterSpacing: 2}}>@ayurpetofficial</div>
    </AbsoluteFill>
  );
};

export const Reel: React.FC = () => (
  <AbsoluteFill style={{background: '#1c1208'}}>
    <Sequence from={starts[8]} durationInFrames={TOTAL - starts[8]}><End /><Grain /></Sequence>
    {SCENES.map((_, k) => 7 - k).map((i) => (
      <Sequence key={i} from={starts[i]} durationInFrames={len(i) + FLIP}><Page i={i} dur={len(i)} /></Sequence>
    ))}
    <Grain />
    {VO.map((_, i) => (<Sequence key={'v' + i} from={starts[i] + LEAD}><Audio src={staticFile(`vo/vo${i + 1}.mp3`)} /></Sequence>))}
    <Audio src={staticFile('music_el.mp3')} volume={(f) => {
      const inVo = VO.some((d, i) => f >= starts[i] + LEAD - 8 && f <= starts[i] + LEAD + d * FPS + 6);
      const fadeOut = interpolate(f, [TOTAL - 45, TOTAL], [1, 0], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'});
      return (inVo ? 0.22 : 0.55) * fadeOut;
    }} />
  </AbsoluteFill>
);
