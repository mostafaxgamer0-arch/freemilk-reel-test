import type { FC } from "react";
import { Composition } from "remotion";
import { EmptyStage } from "./Composition";
import { AirlineBanksReel } from "./videos/reel/airline-banks/AirlineBanksReel";
import { DURATION_IN_FRAMES as AIRLINE_BANKS_DURATION } from "./videos/reel/airline-banks/beats";
import { McdonaldsLandlordReel, DURATION_IN_FRAMES as MCD_DURATION } from "./videos/reel/mcdonalds-landlord/McdonaldsLandlordReel";
import { SystemSmokeReel } from "./videos/reel/system-smoke/SystemSmoke";
import { McdonaldsLandlordV2Reel, DURATION_IN_FRAMES as MCD_V2_DURATION } from "./videos/reel/mcdonalds-landlord-v2/McdonaldsLandlordV2Reel";
import { McdonaldsLandlordV3Reel, DURATION_IN_FRAMES as MCD_V3_DURATION } from "./videos/reel/mcdonalds-landlord-v3/McdonaldsLandlordV3Reel";
import { McdonaldsV4Reel, DURATION_IN_FRAMES as MCD_V4_DURATION } from "./videos/reel/mcdonalds-v4/McdonaldsV4Reel";

export const RemotionRoot: FC = () => {
  return (
    <>
      <Composition
        id="EmptyStage"
        component={EmptyStage}
        durationInFrames={30}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="AirlineBanks"
        component={AirlineBanksReel}
        durationInFrames={AIRLINE_BANKS_DURATION}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="McdonaldsLandlord"
        component={McdonaldsLandlordReel}
        durationInFrames={MCD_DURATION}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="SystemSmoke"
        component={SystemSmokeReel}
        durationInFrames={90}
        fps={30}
        width={1080}
        height={1920}
      />
      <Composition
        id="McdonaldsLandlordV2"
        component={McdonaldsLandlordV2Reel}
        durationInFrames={MCD_V2_DURATION}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={{ debugView: undefined, turntableYaw: undefined }}
      />
      <Composition
        id="McdonaldsLandlordV3"
        component={McdonaldsLandlordV3Reel}
        durationInFrames={MCD_V3_DURATION}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={{ debugView: undefined, turntableYaw: undefined, heroGlb: false }}
      />
      <Composition
        id="McdonaldsV4"
        component={McdonaldsV4Reel}
        durationInFrames={MCD_V4_DURATION}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={{ debugView: undefined, turntableYaw: undefined }}
      />
    </>
  );
};
