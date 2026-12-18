<script lang="ts">
  /** Sauvegarde : exporter la progression dans un fichier, et la réimporter (autre appareil, réinstallation). */
  import { BackupError, parseExport } from '../lib/backup';
  import type { ImportSummary, Profile, ProgressExport } from '../lib/storage/types';

  let {
    profiles,
    onExport,
    onImport,
    onBack,
  }: {
    profiles: Profile[];
    onExport: () => Promise<void>;
    onImport: (data: ProgressExport) => Promise<ImportSummary>;
    onBack: () => void;
  } = $props();

  let message = $state<{ ok: boolean; text: string } | null>(null);
  let busy = $state(false);

  const lastExport = $derived(
    profiles
      .map((p) => p.last_export_at)
      .filter((d): d is string => !!d)
      .sort()
      .at(-1),
  );

  async function doExport() {
    busy = true;
    message = null;
    try {
      await onExport();
      message = { ok: true, text: 'Fichier de sauvegarde créé. Range-le en lieu sûr (Drive, mail à toi-même…).' };
    } catch (e) {
      message = { ok: false, text: `L'export a échoué : ${e instanceof Error ? e.message : e}` };
    } finally {
      busy = false;
    }
  }

  async function pick(e: Event) {
    const input = e.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    message = null;
    try {
      const data = parseExport(await file.text());
      const names = data.profiles.map((p) => p.name).join(', ') || 'aucun';
      const ok = confirm(
        `Importer cette sauvegarde ?\n\nProfils : ${names}\nRéponses : ${data.answers.length}\n\n` +
          'Elle sera fusionnée avec ce qui est déjà sur cet appareil : les profils et réponses du fichier ' +
          'remplacent ceux qui portent le même identifiant, le reste est conservé.',
      );
      if (!ok) return;
      busy = true;
      const s = await onImport(data);
      message = {
        ok: true,
        text: `Import terminé : ${s.newProfiles} nouveau${s.newProfiles > 1 ? 'x' : ''} profil${s.newProfiles > 1 ? 's' : ''}, ${s.newAnswers} nouvelle${s.newAnswers > 1 ? 's' : ''} réponse${s.newAnswers > 1 ? 's' : ''} (sur ${s.answers}).`,
      };
    } catch (err) {
      message = { ok: false, text: err instanceof BackupError ? err.message : `L'import a échoué : ${err instanceof Error ? err.message : err}` };
    } finally {
      busy = false;
    }
  }
</script>

<button type="button" class="discret" onclick={onBack}>← Accueil</button>
<h1>Sauvegarde</h1>

<section class="carte">
  <h2>Exporter</h2>
  <p>
    Ta progression est enregistrée sur cet appareil après chaque réponse. Pour ne rien perdre (changement de téléphone,
    nettoyage du navigateur), télécharge de temps en temps un fichier de sauvegarde. Il contient tous les profils de cet
    appareil.
  </p>
  <p class="muted">
    {#if lastExport}Dernière sauvegarde : {new Date(lastExport).toLocaleDateString('fr-FR', { day: 'numeric', month: 'long', year: 'numeric' })}.
    {:else}Aucune sauvegarde pour l'instant.{/if}
  </p>
  <button type="button" class="principal" disabled={busy} onclick={doExport}>Télécharger la sauvegarde</button>
</section>

<section class="carte">
  <h2>Importer</h2>
  <p>Choisis un fichier de sauvegarde FreeLingo. L'appli te demandera de confirmer avant de l'ajouter.</p>
  <label class="bouton secondaire bouton-fichier">
    Choisir un fichier…
    <input type="file" accept="application/json,.json" onchange={pick} disabled={busy} />
  </label>
</section>

{#if message}
  <p class="carte" class:succes={message.ok} class:echec={!message.ok} role="status">{message.text}</p>
{/if}

<style>
  .bouton-fichier { display: inline-block; cursor: pointer; }
  .bouton-fichier input { position: absolute; width: 1px; height: 1px; opacity: 0; }
  .succes { background: var(--vert-clair); border-color: var(--vert); }
  .echec { background: var(--rouge-clair); border-color: var(--rouge); }
</style>
