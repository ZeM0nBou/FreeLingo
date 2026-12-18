/** Mode hors ligne : enregistre le service worker et signale quand une nouvelle version est prête. */
import { registerSW } from 'virtual:pwa-register';

export const pwa = $state({ updateReady: false, offlineReady: false });
let update: ((reload?: boolean) => Promise<void>) | undefined;

export function startPwa(): void {
  if (!('serviceWorker' in navigator)) return;
  update = registerSW({
    onNeedRefresh: () => (pwa.updateReady = true),
    onOfflineReady: () => (pwa.offlineReady = true),
    // Vérifie s'il y a une nouvelle version toutes les heures quand l'appli reste ouverte.
    onRegisteredSW: (_url, reg) => {
      if (reg) setInterval(() => void reg.update(), 60 * 60 * 1000);
    },
  });
}

export function applyUpdate(): void {
  void update?.(true);
}

/** Installation sur l'écran d'accueil : Chrome propose un événement qu'on garde pour un bouton. */
interface InstallPromptEvent extends Event {
  prompt(): Promise<void>;
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>;
}
let installEvent: InstallPromptEvent | null = null;
export const install = $state({ available: false });

if (typeof window !== 'undefined') {
  window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault();
    installEvent = e as InstallPromptEvent;
    install.available = true;
  });
  window.addEventListener('appinstalled', () => {
    installEvent = null;
    install.available = false;
  });
}

export async function promptInstall(): Promise<void> {
  if (!installEvent) return;
  await installEvent.prompt();
  await installEvent.userChoice;
  installEvent = null;
  install.available = false;
}
