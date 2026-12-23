import { getBlob } from "@/api/client";
import { dataUrlOf } from "@/api/dossierFile";

// `image` is a name from the paper's own figure index; the server serves no other.
export async function getPaperFigure(citekey: string, image: string): Promise<string> {
  return dataUrlOf(await getBlob(`/api/paper/figure?${new URLSearchParams({ citekey, image })}`));
}
