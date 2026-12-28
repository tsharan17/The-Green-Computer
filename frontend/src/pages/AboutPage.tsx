import PublicChrome, { useSiteInfo } from "../components/PublicChrome";
import { ABOUT_INTRO } from "../landingCopy";

/** Who runs the site, what it does and how to reach them. The operator and contact come from the server. */
export default function AboutPage({ signedIn = false }: { signedIn?: boolean }) {
  const cfg = useSiteInfo();
  const email = cfg?.contact_email;
  const contact = email ? <a href={`mailto:${email}`}>{email}</a> : <>the contact address in the footer</>;
  return (
    <PublicChrome signedIn={signedIn}>
      <article className="pub-section pub-prose" aria-labelledby="about-h1">
        <h1 id="about-h1">About The Green Computer</h1>
        <p className="pub-lead">{ABOUT_INTRO}</p>

        <h2>Who runs it</h2>
        <p>The Green Computer is an independent project operated by {cfg?.operator ?? "T Sharan"}. It is in public beta and free to use.</p>

        <h2>Contact</h2>
        <p>Write to {contact} with questions, corrections or requests about your data.</p>

        <h2>Report a security problem</h2>
        <p>
          Write to {contact} and describe what you found and how to repeat it. Please report it privately, and do not look at or change
          other people's data. The <a href="#/legal/acceptable-use">Acceptable Use Policy</a> has the rules.
        </p>

        <h2>Your account and data</h2>
        <ul>
          <li>You can try an example without an account.</li>
          <li>The site has no advertising and no analytics trackers.</li>
          <li>To delete your account, sign in and open <strong>Account</strong>, then <strong>Delete account</strong>. If you cannot sign in, write to us.</li>
          <li>The <a href="#/legal/privacy">Privacy Policy</a> lists what is stored and why, and the <a href="#/legal/terms">Terms</a> say what you can expect.</li>
        </ul>
      </article>
    </PublicChrome>
  );
}
