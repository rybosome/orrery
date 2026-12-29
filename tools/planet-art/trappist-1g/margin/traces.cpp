// Survey both central debris streaks, using the continuous field before tessellation.
#define main buildTerrain
#include "contact.cpp"
#undef main
int main() {
  printf("band,u,v,x_km,y_km,station_km,height_m,net_drop_m,exposed_samples_to_station\n");
  for (const auto *line : {&suture, &wake}) {
    const int begin = 400, end = line == &suture ? 1300 : 1450;
    Pt p{};
    int exposed = 0;
    double length = 0, z0 = 0;
    for (int x = begin; x <= end; x++) {
      const double y = eval(x, *line);
      const auto a = ice(x, y), b = rock(x, y);
      if (x == begin)
        z0 = a.z;
      else
        length += hypot(p.x - a.x, p.y - a.y);
      p = a;
      if (b.z > a.z)
        ++exposed;
      if (x % 50 == 0)
        printf("%s,%d,%.4f,%.5f,%.5f,%.5f,%.3f,%.3f,%d\n", line == &suture ? "inner" : "outer", x, y, a.x,
               a.y, length, a.z * 1000., (z0 - a.z) * 1000., exposed);
    }
    if (exposed || z0 <= p.z)
      return 1;
  }
}
