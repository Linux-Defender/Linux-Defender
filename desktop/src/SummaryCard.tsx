import type { JSX, ReactNode } from "react";

export type SummaryFact = {
  label: string;
  value: ReactNode;
};

/**
 * Shared at-a-glance summary used at the top of data pages.
 *
 * It mirrors the Host environment card on Components: a short heading,
 * optional context sentence, and three labelled facts in the same grid so
 * every tab starts with the same visual rhythm as Audit and Components.
 */
export function SummaryCard({ heading, id, description, facts, className }: {
  heading: string;
  id: string;
  description?: ReactNode;
  facts: readonly SummaryFact[];
  className?: string;
}): JSX.Element {
  return <section className={`card summary-card${className ? ` ${className}` : ""}`} aria-labelledby={id}>
    <h2 className="section-heading" id={id}>{heading}</h2>
    {description ? <p className="muted">{description}</p> : null}
    <div className="summary-facts">
      {facts.map((fact, index) => <div className="summary-fact" key={`${fact.label}-${index}`}>
        <span>{fact.label}</span>
        <strong>{fact.value}</strong>
      </div>)}
    </div>
  </section>;
}
