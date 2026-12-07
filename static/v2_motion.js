// Smooth display of already received text. Never alters stored text or makes model requests.
export function nextReveal(text, shown, immediate=false) {
  const target=text.length;
  if(immediate||shown>target||shown===target)return target;
  const remaining=target-shown;
  // Catch up to large bursts in a few paints instead of simulating slow typing.
  let end=Math.min(target,shown+Math.max(12,Math.ceil(remaining/3)));
  // Do not split a surrogate pair.
  if(end<target&&/[\uD800-\uDBFF]/.test(text[end-1]))end++;
  return end;
}
