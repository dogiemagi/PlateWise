import { useEffect, useState } from "react";
import { api } from "./api.js";

// Fetches `path` whenever params or `rev` (a refresh counter) change. Ignores stale responses.
export function useFetch(path, params, rev = 0) {
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");
  const key = JSON.stringify(params || {});
  useEffect(() => {
    let live = true;
    setErr("");
    api(path, { params }).then((d) => live && setData(d)).catch((e) => live && setErr(e.message));
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, key, rev]);
  return { data, err };
}

export function useDebounced(value, ms = 200) {
  const [v, setV] = useState(value);
  useEffect(() => {
    const t = setTimeout(() => setV(value), ms);
    return () => clearTimeout(t);
  }, [value, ms]);
  return v;
}
