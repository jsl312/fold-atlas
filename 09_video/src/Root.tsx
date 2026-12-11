import {Composition} from "remotion";
import {Intro, TOTAL} from "./Intro";

export const Root = () => (
  <Composition id="FoldAtlasIntro" component={Intro} durationInFrames={TOTAL} fps={30} width={1920} height={1080} />
);
