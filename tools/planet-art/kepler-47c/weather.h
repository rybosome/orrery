#pragma once
#include <cstdint>

constexpr std::uint32_t seed = 470315;
constexpr double surveyLon = 12, surveyLat = 20;
constexpr double observer = 4.3;
// Plan the shelves in a perspective elevation, north up. Entries give
// east position, centre down from the north, half width and optical weight.
// Zero-weight ends let the haze show through before the chart fades.
struct Station {
  double u, v, width, density;
};
constexpr Station north[] = {
    {70, 304, 24, 0},    {210, 292, 34, .43}, {398, 294, 54, .73},
    {567, 306, 52, .82}, {687, 315, 43, .87}, {761, 320, 31, .82},
    {817, 329, 16, .62}, {854, 329, 7, .26},  {890, 327, 1, 0}};
constexpr Station south[] = {{471, 469, 3, 0},    {561, 457, 14, .22},
                             {681, 447, 24, .51}, {783, 438, 26, .58},
                             {880, 444, 21, .43}, {990, 452, 17, .27},
                             {1135, 483, 6, 0}};
struct Eddy {
  double u, v, r, turn;
};
constexpr Eddy hooks[] = {{553, 347, 30, .83},  {616, 348, 18, -.92},
                          {670, 342, 27, .89},  {727, 341, 15, .84},
                          {761, 336, 10, -.6},  {814, 331, 9, .6},
                          {701, 438, 22, -.61}, {876, 442, 19, .51}};
constexpr double corridorWidth = 50, corridorLength = 193;
