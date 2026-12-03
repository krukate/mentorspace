export type Channel = { kind: 'pair' | 'plan' | 'direct'; id: number };
export function openChat(kind: Channel['kind'], id: number) {
  window.dispatchEvent(new CustomEvent('mentorspace-chat', { detail: { kind, id } }));
}
