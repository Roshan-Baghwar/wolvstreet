import { Action, MarketGeometry, ProductCard, SectionHeading } from './PublicLayout'

export default function Home() {
  return <>
    <section className="pub-hero pub-wrap"><div className="pub-hero-copy"><span className="pub-eyebrow"><i /> A trader-development ecosystem</span><h1>Build the trader.<br /><em>Strengthen</em><br />the process.</h1><p>WOLVSTREET brings structured education, disciplined practice, and professional trading environments together under one ecosystem.</p><div className="pub-actions"><Action to="/academy">Explore Academy</Action><Action to="/floor" secondary>Discover the Floor</Action></div></div><MarketGeometry /><div className="pub-hero-foot"><span>BUILT ON DISCIPLINE. DESIGNED FOR DEVELOPMENT.</span><span>01 — THE ECOSYSTEM ↓</span></div></section>
    <section className="pub-section pub-wrap" data-reveal><SectionHeading eyebrow="Two paths. One philosophy." title="Find your next stage.">Build your foundations. Then put your process to work.</SectionHeading><div className="pub-products"><ProductCard /><ProductCard floor /></div></section>
    <section className="pub-philosophy pub-section" data-reveal><div className="pub-wrap pub-philosophy-grid"><SectionHeading eyebrow="The WOLVSTREET standard" title="The edge starts\nwith how you think.">Markets are uncertain. Your principles shouldn’t be.</SectionHeading><ol>{['Capital is sacred.', 'Rules override emotion.', 'Survival comes before profit.', 'Consistency is built through process.'].map((text, index) => <li key={text}><span>0{index + 1}</span>{text}</li>)}</ol></div></section>
    <section className="pub-final pub-wrap" data-reveal><span className="pub-eyebrow">Start with the foundations</span><h2>Take your development seriously.</h2><Action to="/academy">Find your path at Academy</Action></section>
  </>
}
