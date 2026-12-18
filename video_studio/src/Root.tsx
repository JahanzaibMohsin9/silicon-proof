import React from 'react';
import { Composition, Still } from 'remotion';
import { SiliconProofFilm } from './SiliconProofFilm';
import { Thumbnail } from './Thumbnail';
import { FilmProps } from './types';
import filmPropsJson from './film_props.json';

const defaultProps = filmPropsJson as FilmProps;

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="SiliconProofFilm"
        component={SiliconProofFilm as unknown as React.ComponentType<Record<string, unknown>>}
        durationInFrames={80 * 60}
        fps={60}
        width={1920}
        height={1080}
        defaultProps={defaultProps as unknown as Record<string, unknown>}
      />
      <Still
        id="SiliconProofThumbnail"
        component={Thumbnail as unknown as React.ComponentType<Record<string, unknown>>}
        width={1920}
        height={1080}
        defaultProps={defaultProps as unknown as Record<string, unknown>}
      />
    </>
  );
};
