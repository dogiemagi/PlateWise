import React from "react";
import { APP_NAME, CREDIT_HANDLE } from "../config.js";

const A = ({ href, children }) => <a href={href} target="_blank" rel="noopener noreferrer">{children}</a>;

/** Credits shown at the bottom of every page. Attribution for Open Food Facts (ODbL) and USDA data is intentional. */
export default function Footer({ disclaimer = true }) {
  return (
    <footer className="foot" role="contentinfo">
      {disclaimer && (
        <p>PlateWise gives general nutrition guidance, not medical advice. If you have a health condition, are pregnant, or take medication, talk to a doctor or dietitian. Food values are typical averages; photo and AI estimates can be wrong, so check them.</p>
      )}
      <p className="credits">
        <span>© {new Date().getFullYear()} {APP_NAME}</span>
        <span aria-hidden="true">·</span>
        <span>Built by <b>@{CREDIT_HANDLE}</b></span>
      </p>
      <p className="credits small">
        <span>Food data: <A href="https://fdc.nal.usda.gov/">USDA FoodData Central</A> · <A href="https://world.openfoodfacts.org/">Open Food Facts</A> (<A href="https://opendatacommons.org/licenses/odbl/1-0/">ODbL</A>)</span>
        <span aria-hidden="true">·</span>
        <span>Icons: <A href="https://lucide.dev/">Lucide</A></span>
        <span aria-hidden="true">·</span>
        <span>AI: <A href="https://www.anthropic.com/claude">Claude</A></span>
      </p>
    </footer>
  );
}
