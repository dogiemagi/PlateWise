// Maps a food's NAME to the most fitting icon. First matching rule wins, so keep specific rules above general ones.
// Each rule: [pattern, Lucide icon name, tint colour]. Anything unmatched falls back to its food-group icon.
const RED = "#e5484d", ORANGE = "#e8731a", YELLOW = "#d9a000", GREEN = "#2e9e4f", TEAL = "#1f9fb5",
  BLUE = "#3b82c4", PURPLE = "#8a5cd0", PINK = "#c2478f", BROWN = "#a0693b", TAN = "#c98a1b";

export const RULES = [
  // drinks first, so "masala chai (milk & sugar)" is a cup of chai, not milk
  [/coffee|chai|\btea\b/, "Coffee", BROWN],
  [/coconut water|\bwater\b/, "GlassWater", TEAL],
  [/cola|soda/, "CupSoda", RED],
  // dishes that contain other foods' names
  [/burger|sandwich/, "Sandwich", ORANGE],
  [/biryani|pulao|khichdi|curd rice|lemon rice|\brice\b/, "CookingPot", TAN],
  [/pav bhaji/, "Soup", ORANGE],
  [/green beans/, "Sprout", GREEN],
  // protein
  [/omelette|bhurji.*egg/, "EggFried", YELLOW],
  [/\begg/, "Egg", YELLOW],
  [/fish|salmon|prawn|shrimp/, "Fish", BLUE],
  [/chicken|tandoori/, "Drumstick", ORANGE],
  [/mutton|lamb|beef|pork|\bham\b/, "Beef", RED],
  [/whey|protein bar/, "Dumbbell", PURPLE],
  [/tofu|soy chunk|soya/, "Bean", BROWN],
  // pulses & legumes
  [/sprout/, "Sprout", GREEN],
  [/rajma|chickpea|chole|chana|moong|lentil|\bbeans?\b(?! curry)|peas\b/, "Bean", BROWN],
  [/dal\b|sambar|rasam|soup/, "Soup", ORANGE],
  // dairy
  [/paneer|cheese/, "Milk", BLUE],
  [/milk|curd|yogurt|yoghurt|raita|lassi|buttermilk|chaas/, "Milk", BLUE],
  [/ice cream/, "IceCreamCone", PINK],
  // sweets
  [/gulab|jalebi|laddu|kheer|cake|dessert/, "Dessert", PINK],
  [/chocolate|chikki|candy/, "Candy", PINK],
  [/cookie|biscuit/, "Cookie", BROWN],
  [/makhana|popcorn|chips|french fries|\bfries\b/, "Popcorn", YELLOW],
  // fast / street food
  [/pizza/, "Pizza", RED],
  [/vada pav|pav\b/, "Sandwich", ORANGE],
  [/samosa/, "Triangle", ORANGE],
  [/noodle/, "Soup", YELLOW],
  [/pakora|bhajiya|bhel/, "Flame", ORANGE],
  [/medu vada|\bvada\b/, "Donut", BROWN],
  // curries
  [/curry|pav bhaji/, "Soup", ORANGE],
  // grains & breads
  [/white bread|whole wheat bread|\bbread\b/, "Croissant", TAN],
  [/oats|muesli|cereal|porridge|ragi|quinoa|upma|poha/, "Wheat", TAN],
  [/roti|chapati|paratha|naan|puri\b|dosa|idli/, "Wheat", TAN],
  // fruit
  [/banana/, "Banana", YELLOW],
  [/orange|lemon|citrus|fruit juice/, "Citrus", ORANGE],
  [/grape|pomegranate/, "Grape", PURPLE],
  [/berr(y|ies)|cherr|tomato/, "Cherry", RED],
  [/pineapple|jackfruit|chikoo|sapota/, "Citrus", YELLOW],
  [/apple|guava|mango|papaya|watermelon|melon|dates?\b|khajoor|pear\b|peach|plum|kiwi|fig\b|apricot|lychee|custard|coconut, fresh/, "Apple", RED],
  // vegetables
  [/salad|cucumber|spinach|methi|cabbage|lettuce|greens|kale|celery/, "Salad", GREEN],
  [/carrot|beet/, "Carrot", ORANGE],
  [/sweet corn|\bcorn\b/, "Wheat", YELLOW],
  [/broccoli|cauliflower|okra|bhindi|lauki|gourd|turai|karela|green beans|cluster beans|gavar|pumpkin|brinjal|baingan|capsicum|pepper|onion|garlic|radish|mooli|mushroom|zucchini|asparagus|drumstick|moringa/, "Sprout", GREEN],
  [/potato/, "Carrot", BROWN],
  // fats
  [/almond|walnut|peanut|cashew|nuts?\b|coconut chutney|chia|seed/, "Nut", BROWN],
  [/avocado/, "Leaf", GREEN],
  [/oil|ghee|butter/, "Droplet", YELLOW],
];

export function matchFood(name) {
  const n = (name || "").toLowerCase();
  const hit = RULES.find(([re]) => re.test(n));
  return hit ? { icon: hit[1], color: hit[2] } : null;
}
