"""Registry of all 11 general Manim scene templates."""

from src.manim_scenes.library.bar_chart import BarChartScene
from src.manim_scenes.library.big_number import BigNumberScene
from src.manim_scenes.library.comparison import ComparisonScene
from src.manim_scenes.library.cycle_diagram import CycleDiagramScene
from src.manim_scenes.library.flow_diagram import FlowDiagramScene
from src.manim_scenes.library.grid_pattern import GridPatternScene
from src.manim_scenes.library.line_chart import LineChartScene
from src.manim_scenes.library.network_graph import NetworkGraphScene
from src.manim_scenes.library.orbit import OrbitScene
from src.manim_scenes.library.timeline import TimelineScene
from src.manim_scenes.library.wave import WaveScene

LIBRARY_SCENES = {
    "flow_diagram": FlowDiagramScene,
    "cycle_diagram": CycleDiagramScene,
    "comparison": ComparisonScene,
    "bar_chart": BarChartScene,
    "line_chart": LineChartScene,
    "timeline": TimelineScene,
    "big_number": BigNumberScene,
    "network_graph": NetworkGraphScene,
    "wave": WaveScene,
    "orbit": OrbitScene,
    "grid_pattern": GridPatternScene,
}
