import React, { createContext, useContext, useState } from 'react';

const TabsContext = createContext(null);

const Tabs = React.forwardRef(
  ({ className, value, defaultValue, onValueChange, children, ...props }, ref) => {
    const [uncontrolledValue, setUncontrolledValue] = useState(defaultValue || '');
    const isControlled = value !== undefined;
    const activeValue = isControlled ? value : uncontrolledValue;

    const handleValueChange = (nextValue) => {
      if (!isControlled) {
        setUncontrolledValue(nextValue);
      }
      if (onValueChange) {
        onValueChange(nextValue);
      }
    };

    return (
      <TabsContext.Provider value={{ activeValue, onValueChange: handleValueChange }}>
        <div ref={ref} className={className} {...props}>
          {children}
        </div>
      </TabsContext.Provider>
    );
  }
);
Tabs.displayName = 'Tabs';

const TabsList = React.forwardRef(({ className, ...props }, ref) => (
  <div
    ref={ref}
    role="tablist"
    className={`inline-flex h-10 items-center justify-center rounded-md bg-muted p-1 text-muted-foreground ${className || ''}`}
    {...props}
  />
));
TabsList.displayName = 'TabsList';

const TabsTrigger = React.forwardRef(({ className, value, onClick, ...props }, ref) => {
  const ctx = useContext(TabsContext);
  const isActive = ctx?.activeValue === value;

  return (
    <button
      ref={ref}
      type="button"
      role="tab"
      aria-selected={isActive}
      data-state={isActive ? 'active' : 'inactive'}
      onClick={(event) => {
        ctx?.onValueChange?.(value);
        onClick?.(event);
      }}
      className={`inline-flex items-center justify-center whitespace-nowrap rounded-sm px-3 py-1.5 text-sm font-medium ring-offset-background transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50 data-[state=active]:bg-background data-[state=active]:text-foreground data-[state=active]:shadow-sm ${className || ''}`}
      {...props}
    />
  );
});
TabsTrigger.displayName = 'TabsTrigger';

const TabsContent = React.forwardRef(({ className, value, ...props }, ref) => {
  const ctx = useContext(TabsContext);
  if (ctx && ctx.activeValue !== value) {
    return null;
  }

  return (
    <div
      ref={ref}
      role="tabpanel"
      data-state="active"
      className={`mt-2 ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 ${className || ''}`}
      {...props}
    />
  );
});
TabsContent.displayName = 'TabsContent';

export { Tabs, TabsList, TabsTrigger, TabsContent };
