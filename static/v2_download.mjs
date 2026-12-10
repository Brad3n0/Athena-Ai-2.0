// Prefer the verified server-side copy. Older servers still support the normal download route.
export async function saveStudioFile(job, api, browserDownload) {
  const expected='/api/v2/files/'+job.id;
  if (!/^[0-9a-f]{32}$/.test(job.id) || job.download!==expected) throw new Error('No verified document is ready.');
  try {
    const result=await api('v2/files/'+job.id+'/save-downloads','POST',{});
    if(!result.saved_to)throw new Error('The server did not confirm a saved file.');
    return result.message || 'Saved to '+result.saved_to;
  } catch(e) {
    if(e.status!==405 && e.status!==404)throw e;
    // Do not report a local copy: the browser controls its own download destination.
    browserDownload(expected);
    return 'Browser download requested. Check your browser downloads (Ctrl+J) for the file and its destination.';
  }
}
