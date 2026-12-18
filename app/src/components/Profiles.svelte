<script lang="ts">
  /** Profils locaux, sans mot de passe : choisir, créer, renommer, supprimer. */
  import type { Profile } from '../lib/storage/types';

  let {
    profiles,
    currentId,
    onSelect,
    onCreate,
    onRename,
    onDelete,
    onBack,
  }: {
    profiles: Profile[];
    currentId: string;
    onSelect: (id: string) => void;
    onCreate: (name: string) => Promise<void>;
    onRename: (id: string, name: string) => Promise<void>;
    onDelete: (id: string) => Promise<void>;
    onBack: () => void;
  } = $props();

  let newName = $state('');
  let editing = $state<string | null>(null);
  let editName = $state('');

  async function create(e: SubmitEvent) {
    e.preventDefault();
    const name = newName.trim();
    if (!name) return;
    await onCreate(name);
    newName = '';
  }

  async function rename(e: SubmitEvent, id: string) {
    e.preventDefault();
    const name = editName.trim();
    if (name) await onRename(id, name);
    editing = null;
  }

  async function remove(p: Profile) {
    if (profiles.length <= 1) return;
    if (!confirm(`Supprimer le profil « ${p.name} » et toute sa progression ? C'est définitif, sauf si tu as une sauvegarde.`)) return;
    await onDelete(p.id);
  }
</script>

<button type="button" class="discret" onclick={onBack}>← Accueil</button>
<h1>Profils</h1>
<p class="muted">Chaque personne qui utilise cet appareil peut avoir son profil et sa propre progression.</p>

{#each profiles as p (p.id)}
  <section class="carte profil" class:actif={p.id === currentId}>
    {#if editing === p.id}
      <form onsubmit={(e) => rename(e, p.id)} class="ligne">
        <input type="text" bind:value={editName} aria-label="Nouveau nom" maxlength="40" />
        <button type="submit" class="principal">OK</button>
      </form>
    {:else}
      <p class="nom">{p.name}{#if p.id === currentId}{' '}<span class="muted">(profil actuel)</span>{/if}</p>
      <div class="ligne">
        {#if p.id !== currentId}
          <button type="button" class="principal" onclick={() => onSelect(p.id)}>Utiliser ce profil</button>
        {/if}
        <button
          type="button"
          class="secondaire"
          onclick={() => {
            editing = p.id;
            editName = p.name;
          }}>Renommer</button
        >
        {#if profiles.length > 1}
          <button type="button" class="secondaire danger" onclick={() => remove(p)}>Supprimer</button>
        {/if}
      </div>
    {/if}
  </section>
{/each}

<form class="carte" onsubmit={create}>
  <h2>Nouveau profil</h2>
  <div class="ligne">
    <input type="text" bind:value={newName} placeholder="Prénom" aria-label="Nom du nouveau profil" maxlength="40" />
    <button type="submit" class="principal" disabled={!newName.trim()}>Créer</button>
  </div>
</form>

<style>
  .profil.actif { border-color: var(--bleu); }
  .nom { font-weight: 700; font-size: 1.1rem; margin: 0 0 8px; }
  .ligne { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .ligne .principal { width: auto; }
  .ligne input { flex: 1; min-width: 10em; }
  .danger { color: var(--rouge); border-color: var(--rouge); }
</style>
