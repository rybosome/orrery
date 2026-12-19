// Artist controls. K1 camera plane, x east and y south. Values outside
// the opening turn inward to close the two ends. No source images needed.
constexpr double north[][2] = {
    {220, 829}, {314, 751}, {410, 679},  {478, 642},  {531, 628},  {559, 615},  {607, 608},
    {638, 589}, {672, 581}, {715, 543},  {748, 535},  {797, 511},  {843, 461},  {882, 452},
    {930, 418}, {964, 413}, {1014, 388}, {1055, 406}, {1095, 460}, {1125, 543}, {1150, 680}};
constexpr double south[][2] = {{220, 747},  {320, 771},  {430, 761},  {520, 750}, {603, 745},
                               {680, 729},  {765, 687},  {833, 662},  {886, 642}, {961, 630},
                               {1021, 611}, {1090, 564}, {1110, 512}, {1133, 439}};

// A plume curls from its western root to a free eastern tip.
// Endpoint slopes are rise/run in the camera plane, width is a half-width.
struct Plume {
  double x0, y0, x1, y1, m0, m1, width, density;
};
constexpr Plume comb[] = {
    {311, 780, 491, 725, -.08, -.35, 3, .48},   {383, 766, 568, 689, -.12, -.32, 4, .44},
    {436, 757, 635, 679, -.04, -.17, 2, .5},    {488, 763, 642, 684, -.20, -.63, 5, .74},
    {536, 757, 678, 684, -.14, -.48, 3, .55},   {557, 761, 738, 646, -.23, -.53, 4, .54},
    {580, 751, 792, 601, -.04, -.17, 6.4, .95}, {648, 732, 824, 611, -.18, -.54, 4, .64},
    {669, 724, 939, 600, -.26, -.16, 6, .83},   {735, 706, 902, 570, -.48, -.39, 4, .59},
    {768, 688, 962, 579, -.57, -.72, 6, .65},   {808, 665, 1032, 546, -.42, -.76, 3, .62},
    {886, 665, 1011, 559, -.10, -.80, 4, .48},  {953, 659, 1089, 529, -.4, -1.1, 6, .48}};
constexpr unsigned seed = 470137;
constexpr double northRoll = 11, southShear = 13;
constexpr double rowSpacing = .036; // radians between low cloud streets
