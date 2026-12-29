import { appMessages } from './messages/strings';
import styles from './RouteFallback.module.css';

export const RouteFallback = () => {
  return (
    <section
      className={styles.root}
      role="status"
      aria-live="polite"
      aria-busy="true"
    >
      <p className={styles.message}>{appMessages.routeLoading}</p>
    </section>
  );
};
