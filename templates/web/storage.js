async function api(path, method='GET', data) {
  if (!path) return schema;
  const [, entity, id] = path.split('/');
  const key = 'crud-maker:' + schema.name + ':' + entity;
  const state = JSON.parse(localStorage.getItem(key) || '{"seq":0,"rows":[]}');
  if (method==='GET') return state.rows;
  const pos = state.rows.findIndex(row => row.id===Number(id));
  if (method!=='POST' && pos<0) throw Error('Este registro já foi removido.');
  if (method==='DELETE') state.rows.splice(pos,1);
  else if (method==='POST') state.rows.push({...data, id:++state.seq});
  else if (method==='PUT') state.rows[pos] = {...data, id:Number(id)};
  else throw Error('Operação inválida');
  localStorage.setItem(key, JSON.stringify(state));
  return state.rows;
}
