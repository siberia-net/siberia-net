import { SplitLetters } from "./SplitLetters";

type Props = {
  onNavigate: (path: string) => void;
};

export function ShowcasePage({ onNavigate }: Props) {
  return (
    <main className="showcase" id="main">
      <section className="hero shell" aria-labelledby="showcase-title">
        <h1 className="hero-title" id="showcase-title" aria-label="KARDON">
          <SplitLetters text="KARDON" />
        </h1>

        <p className="hero-serif">
          материя сектора
          <span>живая территория / локальный контур</span>
        </p>

        <div className="k2-brief">
          <article className="k2-brief-block">
            <div className="k2-brief-head">
              <span className="k2-brief-index">01</span>
              <span className="k2-brief-label">Боль</span>
            </div>
            <p className="k2-brief-text">
              Разрозненные снимки, ручные обзвоны, потерянные минуты.
            </p>
          </article>

          <article className="k2-brief-block">
            <div className="k2-brief-head">
              <span className="k2-brief-index">02</span>
              <span className="k2-brief-label">В контуре</span>
            </div>
            <dl className="k2-figures">
              <div>
                <dt>5</dt>
                <dd>аппаратов</dd>
              </div>
              <div>
                <dt>3</dt>
                <dd>состояния</dd>
              </div>
              <div>
                <dt>0</dt>
                <dd>облака</dd>
              </div>
            </dl>
          </article>

          <article className="k2-brief-block k2-brief-action">
            <div className="k2-brief-head">
              <span className="k2-brief-index">03</span>
              <span className="k2-brief-label">Пульт</span>
            </div>
            <button className="btn btn-primary" onClick={() => onNavigate("/console")}>
              Открыть пульт
            </button>
            <button className="k2-text-link" onClick={() => onNavigate("/app")}>
              Анализатор фото
            </button>
          </article>
        </div>
      </section>
    </main>
  );
}
