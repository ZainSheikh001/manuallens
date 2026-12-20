import Ask from "./ask";
import styles from "./page.module.css";

export default function Home() {
  return (
    <main className={styles.main}>
      <header className={styles.header}>
        <h1>ManualLens</h1>
        <p>
          Ask a question about an air conditioner or washer manual, or upload a photo of a part.
          Every answer cites the manual page it came from.
        </p>
      </header>
      <Ask />
    </main>
  );
}
