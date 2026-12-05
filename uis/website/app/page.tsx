const menu = [
  { name: "Churrasco Brasaland", description: "300 g de carne de res a la parrilla, papas fritas, chimichurri y ensalada de vegetales frescos", price: 62000 },
  { name: "Punta de anca", description: "350 g de punta de anca, a la parrilla con guacamole, tomate asado y verduras salteadas", price: 72000 },
  { name: "Costillas BBQ", description: "400 g de costillas de cerdo glaseadas con salsa de la casa, papás rústicas y coleslaw", price: 59000 },
  { name: "Picaña", description: "350 g de picaña, corte premium con yuca crocante, ensalada de lechuga y tomate", price: 78000 },
  { name: "Entrecot", description: "300 g de entrecot, acompañado de vegetales asados, papas criollas y chimichurri", price: 72000 },
  { name: "Media tabla Brasaland", description: "500 g de degustación de tres cortes con guarniciones variadas, ideal para dos personas", price: 105000 },
  { name: "Pechuga a la brasa", description: "250 g de pechuga de pollo marinada en hierbas, con ensalada de repollo morado y maíz tostado", price: 52000 },
  { name: "Cerdo BBQ", description: "350 g de costilla de cerdo glaseada, papas rústicas y vegetales a la parrilla", price: 58000 },
  { name: "Parrillada familiar Brasaland", description: "1.5 kg de parrillada variada: punta de anca, churrasco, costillas, picaña, pechuga y cerdo BBQ con guarniciones para toda la mesa: papas rústicas, yuca crocante, guacamole, chimichurri, vegetales asados, maíz tostado, ensalada de repollo morado y arepas de maíz. ¡Para 5 personas!", price: 200000 },
];

const prices = new Intl.NumberFormat("es-CO", {
  style: "currency",
  currency: "COP",
  maximumFractionDigits: 0,
});

export default function Home() {
  return (
    <div className="site-shell">
      <header className="site-header">
        <a className="brand" href="#inicio" aria-label="Brasaland, inicio">BRASALAND<span>.</span></a>
        <nav className="navigation" aria-label="Navegación principal">
          <a href="#inicio">Inicio</a><a href="#nosotros">Sobre nosotros</a><a href="#carta">Carta</a><a href="#contacto">Contacto</a>
        </nav>
        <a className="header-link" href="mailto:hola@brasaland.com?subject=Reserva">Reservar mesa <span aria-hidden="true">↗</span></a>
      </header>
      <main>
        <section className="hero" id="inicio">
          <img className="hero-image" src="https://images.unsplash.com/photo-1544025162-d76694265947?auto=format&fit=crop&w=1800&q=80" alt="Carnes y acompañamientos a la parrilla" fetchPriority="high" />
          <div className="hero-shade" />
          <div className="hero-content"><p className="eyebrow light">Fuego, sabor y buena compañía</p><h1>Brasaland</h1><p className="hero-description">La buena mesa comienza en la brasa.</p><a className="action action-light" href="#carta">Explorar la carta <span aria-hidden="true">↗</span></a></div>
          <p className="hero-note">Medellín <span> / </span> Miami</p>
        </section>
        <section className="intro section-wrap" id="nosotros">
          <div><p className="eyebrow">A nuestra manera</p><h2>El fuego nos reúne.</h2></div>
          <div className="intro-copy"><p>Cortes seleccionados, parrilla encendida y una mesa para compartir. Así disfrutamos cada encuentro en Brasaland.</p><a className="text-link" href="#contacto">Encuentra tu sede <span aria-hidden="true">↗</span></a></div>
        </section>
        <section className="food-section" aria-labelledby="food-heading">
          <div className="section-wrap food-heading"><div><p className="eyebrow">Directo de la parrilla</p><h2 id="food-heading">Para abrir el apetito.</h2></div><a className="text-link" href="#carta">Ver la carta <span aria-hidden="true">↗</span></a></div>
          <div className="food-grid section-wrap">
            <figure><img src="https://images.unsplash.com/photo-1558030006-450675393462?auto=format&fit=crop&w=1100&q=80" alt="Corte de carne servido con guarnición" loading="lazy" /><figcaption>Buenos cortes <span>01 / 03</span></figcaption></figure>
            <figure><img src="https://images.unsplash.com/photo-1555939594-58d7cb561ad1?auto=format&fit=crop&w=800&q=80" alt="Plato preparado a la parrilla" loading="lazy" /><figcaption>Al fuego <span>02 / 03</span></figcaption></figure>
            <figure><img src="https://images.unsplash.com/photo-1546833999-b9f581a1996d?auto=format&fit=crop&w=800&q=80" alt="Carne a la parrilla lista para compartir" loading="lazy" /><figcaption>Para compartir <span>03 / 03</span></figcaption></figure>
          </div>
        </section>
        <section className="menu-section" id="carta">
          <div className="section-wrap menu-layout">
            <div className="menu-heading"><p className="eyebrow light">Para disfrutar sin prisa</p><h2>Nuestra<br />carta.</h2><p>El sabor de la brasa, servido a tu mesa.</p></div>
            <div><div className="menu-label"><span>De la parrilla</span><span>Precio</span></div>
              {menu.map((item) => <article className="menu-item" key={item.name}><div><h3>{item.name}</h3><p>{item.description}</p></div><strong>{prices.format(item.price)}</strong></article>)}
              <p className="menu-disclaimer">Precios de referencia en pesos colombianos.</p>
            </div>
          </div>
        </section>
        <section className="contact-section section-wrap" id="contacto">
          <div><p className="eyebrow">Nos vemos pronto</p><h2>Siempre hay un lugar<br />en la mesa.</h2></div>
          <div><p>¿Quieres reservar o saber más sobre nuestras sedes?</p><a className="action action-dark" href="mailto:hola@brasaland.com?subject=Reserva">Escríbenos <span aria-hidden="true">↗</span></a></div>
        </section>
      </main>
      <footer className="footer">
        <div className="section-wrap footer-grid">
          <div><a className="brand footer-brand" href="#inicio">BRASALAND<span>.</span></a><p>La buena mesa comienza en la brasa.</p></div>
          <div><h2>Encuéntranos</h2><a href="https://www.google.com/maps/search/?api=1&query=Brasaland+Medellin" target="_blank" rel="noreferrer">Medellín, Colombia ↗</a><a href="https://www.google.com/maps/search/?api=1&query=Brasaland+Miami" target="_blank" rel="noreferrer">Miami, Estados Unidos ↗</a></div>
          <div><h2>Contacto</h2><a href="mailto:hola@brasaland.com">hola@brasaland.com</a><a href="mailto:hola@brasaland.com?subject=Trabaja%20con%20nosotros">Trabaja con nosotros ↗</a></div>
          <div><h2>Síguenos</h2><div className="social-icons"><a href="https://www.instagram.com/" target="_blank" rel="noreferrer" aria-label="Instagram" title="Instagram"><img src="https://cdn.jsdelivr.net/npm/simple-icons@v12/icons/instagram.svg" alt="" /></a><a href="https://www.facebook.com/" target="_blank" rel="noreferrer" aria-label="Facebook" title="Facebook"><img src="https://cdn.jsdelivr.net/npm/simple-icons@v12/icons/facebook.svg" alt="" /></a></div></div>
        </div>
        <div className="section-wrap footer-bottom"><span>© 2026 Brasaland</span><a href="#inicio">Volver arriba ↑</a></div>
      </footer>
    </div>
  );
}
